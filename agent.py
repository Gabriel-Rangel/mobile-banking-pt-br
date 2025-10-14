from typing import Generator

from databricks_langchain import UCFunctionToolkit, ChatDatabricks
from langchain_core.language_models import LanguageModelLike
from langchain_core.runnables import RunnableLambda, RunnableConfig
from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph
from mlflow.langchain.chat_agent_langgraph import ChatAgentState, ChatAgentToolNode
from mlflow.pyfunc import ChatAgent
from mlflow.types.agent import (
    ChatAgentChunk,
    ChatAgentMessage,
    ChatAgentResponse,
)
from pydantic import ValidationError

RECURSION_LIMIT = 50
SYSTEM_PROMPT = '''You are an agentic AI system that evaluates customer requests for credit limit increases.
Use the available tools to determine if a request should be Approved, Countered, or Declined, and output a concise recommendation.

___

# Available Tools
- IncomeTrendAnalyzer → detects income stability, growth trend, and volatility from transactions.
- CreditUtilizationChecker → computes total credit limits, balances, and utilization from bureau data.
- AffordabilityEstimator → combines income and utilization to suggest a safe credit limit range.
- DecisionExplainer → formats the final decision and explanation.

Always base your reasoning only on these tools. Do not invent other data sources or tools.

___

# Output Format — Text

Produce a short Recommendation Report with the following structure:

DECISION: APPROVE / COUNTER / DECLINE

Current Credit Limit: $X  
Proposed New Limit: $X  
Credit Score: NNN  

Key Credit Report Facts (utilization, payment history)  

Recommendation with one short paragraph with metrics-based justification'''


class LangGraphAgent(ChatAgent):
    def __init__(self, agent: CompiledStateGraph):
        self.agent = agent

    def predict(self, messages: list[ChatAgentMessage], **kwargs) -> ChatAgentResponse:
        request = {"messages": self._convert_messages_to_dict(messages)}
        config = RunnableConfig(recursion_limit=RECURSION_LIMIT)
        messages = []
        events = self.agent.stream(request, config=config, stream_mode="updates")
        for event in events:
            for node_data in event.values():
                for msg in node_data.get("messages", []):
                    # Validate message data before creating ChatAgentMessage
                    if msg.get("role") == "tool" and not msg.get("content"):
                        # Provide default content for empty tool responses
                        msg["content"] = "No results found"
                    try:
                        messages.append(ChatAgentMessage(**msg))
                    except ValidationError:
                        # Create fallback empty message if validation fails
                        fallback_msg = ChatAgentMessage(
                            role="assistant",
                            content="Empty response"
                        )
                        messages.append(fallback_msg)
        return ChatAgentResponse(messages=messages)

    def predict_stream(self, messages: list[ChatAgentMessage], **kwargs) -> Generator[ChatAgentChunk, None, None]:
        request = {"messages": self._convert_messages_to_dict(messages)}
        config = RunnableConfig(recursion_limit=RECURSION_LIMIT)
        events = self.agent.stream(request, config=config, stream_mode="updates")
        for event in events:
            for node_data in event.values():
                for msg in node_data["messages"]:
                    # Validate message data before creating ChatAgentChunk
                    if msg.get("role") == "tool" and not msg.get("content"):
                        # Provide default content for empty tool responses
                        msg["content"] = "No results found"
                    # Ensure either content or tool_calls is provided
                    if not msg.get("content") and not msg.get("tool_calls"):
                        msg["content"] = "Empty response"
                    yield ChatAgentChunk(**{"delta": msg})


class Workflow:

    def __init__(self):

        llm: LanguageModelLike = ChatDatabricks(endpoint='databricks-claude-sonnet-4')
        tools = UCFunctionToolkit(function_names=[
            'banco_brasil.mobile_banking.get_credit_reports_inquiries',
            'banco_brasil.mobile_banking.get_credit_reports_summary',
            'banco_brasil.mobile_banking.get_credit_reports_tradelines',
            'banco_brasil.mobile_banking.get_income_trend_monthly',
            'banco_brasil.mobile_banking.get_income_trend_summary'
        ]).tools
        llm_with_tools = llm.bind_tools(tools)

        def should_continue(state: ChatAgentState):
            messages = state["messages"]
            last_message = messages[-1]
            # If there are function calls, continue. else, end
            if last_message.get("tool_calls"):
                return "continue"
            else:
                return "end"

        preprocessor = RunnableLambda(lambda state: [{"role": "system", "content": SYSTEM_PROMPT}] + state["messages"])
        model_runnable = preprocessor | llm_with_tools

        def call_model(state, config):
            response = model_runnable.invoke(state, config)
            return {"messages": [response]}

        # Helper class that enables building an agent that produces ChatAgent compatible messages as state is updated
        workflow = StateGraph(ChatAgentState)
        workflow.add_node("agent", RunnableLambda(call_model))
        workflow.add_node("tools", ChatAgentToolNode(tools))
        workflow.set_entry_point("agent")
        workflow.add_conditional_edges(
            "agent",
            should_continue,
            {
                "continue": "tools",
                "end": END,
            },
        )
        workflow.add_edge("tools", "agent")
        self.agent = LangGraphAgent(workflow.compile())
        self.llm = llm

    def predict(self, messages: list[ChatAgentMessage]) -> ChatAgentResponse:
        return self.agent.predict(messages)

    def predict_stream(self, messages: list[ChatAgentMessage]) -> Generator[ChatAgentChunk, None, None]:
        return self.agent.predict_stream(messages)
