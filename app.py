from flask import Flask, render_template, request, jsonify
import time
import random
from datetime import datetime
import uuid
import json
import os
from mlflow.types.agent import ChatAgentMessage

try:
    from branding import BrandFetcher, BrandIdentity
    BRANDING_AVAILABLE = True
    # Initialize BrandFetcher - you'll need to set your API key
    BRAND_API_KEY = os.environ.get('BRAND_API_KEY')
    if BRAND_API_KEY:
        BRAND_FETCHER = BrandFetcher(BRAND_API_KEY)
    else:
        BRAND_FETCHER = None
        print("Warning: BRAND_API_KEY not set, using mock branding data")
except ImportError:
    BRANDING_AVAILABLE = False
    BRAND_FETCHER = None
    BrandIdentity = None

try:
    from agent import Workflow
    AGENT_AVAILABLE = True
    # Pre-initialize the agent for better performance
    print("Initializing AI agent...")
    GLOBAL_AGENT = Workflow()
    print("AI agent initialized successfully!")
except ImportError:
    AGENT_AVAILABLE = False
    Workflow = None
    GLOBAL_AGENT = None
except Exception as e:
    print(f"Error initializing AI agent: {e}")
    AGENT_AVAILABLE = False
    GLOBAL_AGENT = None

app = Flask(__name__)

def get_mock_brand_identity():
    mock_brand = {
      "brand_name": "Chase",
      "images": {
        "logo": {
          "url": "https://cdn.brandfetch.io/idudVYts5w/theme/light/logo.svg?c=1bxidGbtGuEM7jbJoA57o",
          "background_color": "#D3D3D3"
        },
        "icon": {
          "url": "https://cdn.brandfetch.io/idudVYts5w/w/400/h/400/theme/dark/icon.jpeg?c=1bxidGbtGuEM7jbJoA57o",
          "background_color": "#A9A9A9"
        },
        "symbol": {
          "url": "https://cdn.brandfetch.io/idudVYts5w/theme/dark/symbol.svg?c=1bxidGbtGuEM7jbJoA57o",
          "background_color": "#A9A9A9"
        }
      },
      "colors": {
        "color_dark": "#717171",
        "color_light": "#ffffff",
        "color_accent": "#117aca"
      }
    }
    return mock_brand  # Default to Chase if not found

def save_brand_to_cache(brand_name: str, brand_identity):
    """Save brand identity to local cache file"""
    try:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        brands_dir = os.path.join(current_dir, "brands")
        
        # Create brands directory if it doesn't exist
        os.makedirs(brands_dir, exist_ok=True)
        
        # Create safe filename from brand name
        safe_name = "".join(c for c in brand_name if c.isalnum() or c in (' ', '-', '_')).strip()
        safe_name = safe_name.replace(' ', '_').lower()
        cache_file = os.path.join(brands_dir, f"{safe_name}.json")
        
        # Convert brand identity to dict if it's an object
        cache_data = brand_identity.model_dump_json(indent=2)
        with open(cache_file, 'w') as f:
            f.write(cache_data)
        print(f"Saved brand identity for '{brand_name}' to cache: {cache_file}")
        return True
        
    except Exception as e:
        print(f"Error saving brand to cache for {brand_name}: {e}")
        return False

def load_brand_from_cache(brand_name: str):
    """Load brand identity from local cache file"""
    try:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        brands_dir = os.path.join(current_dir, "brands")
        
        # Create safe filename from brand name
        safe_name = "".join(c for c in brand_name if c.isalnum() or c in (' ', '-', '_')).strip()
        safe_name = safe_name.replace(' ', '_').lower()
        cache_file = os.path.join(brands_dir, f"{safe_name}.json")
        
        if os.path.exists(cache_file):
            with open(cache_file, 'r') as f:
                cache_data = BrandIdentity(**json.load(f))
            print(f"Loaded brand identity for '{brand_name}' from cache: {cache_file}")
            return cache_data
        
        return None
        
    except Exception as e:
        print(f"Error loading brand from cache for {brand_name}: {e}")
        return None

def get_brand_identity(brand_name: str):
    """Get brand identity from cache, API, or mock data"""
    try:
        # First, try to load from cache
        cached_brand = load_brand_from_cache(brand_name)
        if cached_brand:
            return cached_brand
        
        # If not in cache, try to fetch from API
        if BRAND_FETCHER:
            try:
                print(f"Fetching brand identity for '{brand_name}'")
                brand_identity = BRAND_FETCHER.get_brand_identity(brand_name)
                # Save to cache for future use
                save_brand_to_cache(brand_name, brand_identity)
                return brand_identity
            except Exception as e:
                print(f"Error fetching brand identity from API for {brand_name}: {e}")
                print("Falling back to mock brand data")
        
        # Fallback to mock data
        return get_mock_brand_identity()
        
    except Exception as e:
        print(f"Error in get_brand_identity for {brand_name}: {e}")
        # Return default brand identity if everything fails
        return get_mock_brand_identity()

def generate_branded_stylesheet(brand_identity, base_stylesheet: str):
    """Generate a branded stylesheet using LLM agent"""
    try:
        if AGENT_AVAILABLE and GLOBAL_AGENT and hasattr(brand_identity, 'convert'):
            # Use the brand identity's convert method if it exists
            try:
                return brand_identity.convert(base_stylesheet)
            except Exception as e:
                print(f"Error generating LLM branded stylesheet: {e}")
                print("Falling back to simple branding")
                return apply_simple_branding(brand_identity, base_stylesheet)
        else:
            return apply_simple_branding(brand_identity, base_stylesheet)
    except Exception as e:
        print(f"Error in generate_branded_stylesheet: {e}")
        print("Returning default stylesheet")
        return base_stylesheet

def apply_simple_branding(brand_identity, base_stylesheet: str):
    """Apply simple color substitutions when LLM is not available"""
    try:
        branded_css = base_stylesheet
        
        # Extract brand colors with safe defaults
        if isinstance(brand_identity, dict):
            colors = brand_identity.get('colors', {})
            dark_color = colors.get('color_dark', '#00AEEF')
            light_color = colors.get('color_light', '#E6F3FF') 
            accent_color = colors.get('color_accent', '#0066CC')
        else:
            # Handle BrandIdentity object with safe attribute access
            try:
                dark_color = getattr(brand_identity.colors, 'color_dark', '#00AEEF') if hasattr(brand_identity, 'colors') else '#00AEEF'
                light_color = getattr(brand_identity.colors, 'color_light', '#E6F3FF') if hasattr(brand_identity, 'colors') else '#E6F3FF'
                accent_color = getattr(brand_identity.colors, 'color_accent', '#0066CC') if hasattr(brand_identity, 'colors') else '#0066CC'
            except Exception as e:
                print(f"Error accessing brand colors: {e}")
                # Use default colors
                dark_color = '#00AEEF'
                light_color = '#E6F3FF'
                accent_color = '#0066CC'
        
        # Safely replace colors
        try:
            if dark_color and dark_color != '#00AEEF':
                branded_css = branded_css.replace('#00AEEF', dark_color)
            if accent_color and accent_color != '#00205B':
                branded_css = branded_css.replace('#00205B', accent_color)
            if light_color and light_color != '#667eea':
                branded_css = branded_css.replace('#667eea', light_color)
            if accent_color and accent_color != '#764ba2':
                branded_css = branded_css.replace('#764ba2', accent_color)
        except Exception as e:
            print(f"Error applying color replacements: {e}")
            # Return original stylesheet if color replacement fails
            return base_stylesheet
        
        return branded_css
        
    except Exception as e:
        print(f"Error in apply_simple_branding: {e}")
        print("Returning default stylesheet")
        return base_stylesheet

def load_users_from_credit_reports():
    """Load users from user JSON files and credit report JSON files"""
    current_dir = os.path.dirname(os.path.abspath(__file__))
    credit_reports_dir = os.path.join(current_dir, "data", "credit_reports")
    users_dir = os.path.join(current_dir, "data", "users")
    users = {}
    
    id_mapping = {
        "CXF-DBX-0001": "ana_julia",
        "CXF-DBX-0002": "carlos_ferreira", 
        "CXF-DBX-0003": "ana_sanchez",
        "CXF-DBX-0004": "lucas_martins"
    }
    
    try:
        for filename in os.listdir(users_dir):
            if filename.startswith('CXF-DBX-') and filename.endswith('.json'):
                customer_id = filename.replace('.json', '')
                user_id = id_mapping.get(customer_id, customer_id.lower().replace('-', '_'))
                
                # Load user data (primary source)
                user_data_path = os.path.join(users_dir, filename)
                with open(user_data_path, 'r') as f:
                    user_data = json.load(f)
                
                # Load corresponding credit report for additional data
                credit_report_path = os.path.join(credit_reports_dir, filename)
                report = {}
                if os.path.exists(credit_report_path):
                    with open(credit_report_path, 'r') as f:
                        report = json.load(f)
                
                # Create user profile using data from user JSON files
                users[user_id] = {
                    "id": customer_id,
                    "name": user_data['name'],
                    "account": user_data.get('account', "**** 0000"),
                    "balance": user_data['balance'],
                    "credit_limit": user_data['credit_limit'],
                    "credit_used": user_data['credit_used'],
                    "transactions": user_data['transactions'],
                    "credit_score": user_data['credit_score'],
                    "monthly_income": user_data['monthly_income'],
                    "employment": user_data['employment'],
                    "model_output": user_data.get('model_output', ''),
                    "model_decision": user_data.get('model_decision', ''),
                    "new_credit_limit": user_data.get('new_credit_limit', ''),
                    "profile_description": user_data.get('profile_description', ''),
                    "credit_report": report
                }
    
    except Exception as e:
        print(f"Error loading user data: {e}")
        users = {}
    
    return users

# Load users from credit report data
USERS = load_users_from_credit_reports()

@app.route('/')
def institution_setup():
    """Financial institution setup page"""
    return render_template('institution_setup.html')

@app.route('/demo')
def user_selection_page():
    """Landing page with user selection after institution setup"""
    return render_template('landing.html', users=USERS)

@app.route('/demo/<user_id>')
def demo_page(user_id):
    """Main demo page for selected user"""
    if user_id not in USERS:
        return "User not found", 404
    
    user = USERS[user_id]
    return render_template('demo.html', user=user, user_id=user_id)

@app.route('/api/credit/request-increase', methods=['POST'])
def request_credit_increase():
    """Initiate credit limit increase request"""
    user_id = request.json.get('user_id')
    ai_mode = request.json.get('ai_mode', False)
    
    if user_id not in USERS:
        return jsonify({"error": "User not found"}), 404
    
    # Simulate processing delay
    time.sleep(0.8 + random.random() * 1.2)
    
    request_id = f"CR-2025-{random.randint(100, 999)}"
    
    return jsonify({
        "requestId": request_id,
        "status": "initiated",
        "timestamp": datetime.now().isoformat(),
        "processingMode": "AI-Augmented" if ai_mode else "Rule-Based"
    })

@app.route('/api/user/transaction-history', methods=['POST'])
def get_transaction_history():
    """Get user transaction history for analysis"""
    user_id = request.json.get('user_id')
    
    if user_id not in USERS:
        return jsonify({"error": "User not found"}), 404
    
    user = USERS[user_id]
    
    # Simulate processing delay
    time.sleep(0.8 + random.random() * 1.2)
    
    total_spent = sum(abs(t['amount']) for t in user['transactions'] if t['amount'] < 0)
    avg_monthly_spend = total_spent / 3  # Assuming 3 months of data
    
    return jsonify({
        "transactions": len(user['transactions']),
        "totalSpent": round(total_spent, 2),
        "avgMonthlySpend": round(avg_monthly_spend, 2),
        "income": user['monthly_income']
    })

@app.route('/api/credit-bureau/soft-inquiry', methods=['POST'])
def credit_bureau_inquiry():
    """Perform credit bureau soft inquiry"""
    user_id = request.json.get('user_id')
    
    if user_id not in USERS:
        return jsonify({"error": "User not found"}), 404
    
    user = USERS[user_id]
    
    # Simulate processing delay
    time.sleep(0.8 + random.random() * 1.2)
    
    return jsonify({
        "bureauId": "EXP",
        "score": user['credit_score'],
        "status": "completed",
        "factors": ["Payment history", "Credit utilization", "Length of credit history"]
    })

@app.route('/api/risk-assessment/analyze', methods=['POST'])
def risk_assessment():
    """Analisa o risco e fornece uma recomendação"""
    user_id = request.json.get('user_id')
    ai_mode = request.json.get('ai_mode', False)
    
    if user_id not in USERS:
        return jsonify({"error": "Usuário não encontrado"}), 404
    
    user = USERS[user_id]
    
    # Simula um atraso no processamento
    time.sleep(0.8 + random.random() * 1.2)
    
    # Cálculo de risco simples baseado no score de crédito e utilização
    credit_utilization = (user['credit_used'] / user['credit_limit']) * 100
    
    if user['credit_score'] >= 750:
        risk_score = "BAIXO"
        max_increase = 3000
        recommendation = "APROVAR"
    elif user['credit_score'] >= 700:
        risk_score = "MÉDIO"
        max_increase = 2000
        recommendation = "APROVAR"
    else:
        risk_score = "MÉDIO-ALTO"
        max_increase = 1000
        recommendation = "CONDICIONAL"
    
    # O modo IA fornece uma análise mais detalhada
    if ai_mode:
        # Leva em conta a renda e os padrões de gastos
        income_ratio = user['monthly_income'] / (user['credit_used'] / 12)  # Relação dívida/renda mensal
        if income_ratio > 10 and user['credit_score'] > 700:
            max_increase += 500
            risk_score = "BAIXO" if risk_score == "MÉDIO" else risk_score
    
    return jsonify({
        "riskScore": risk_score,
        "recommendation": recommendation,
        "maxIncrease": max_increase,
        "processingMode": "Aprimorado por IA" if ai_mode else "Baseado em Regras",
        "factors": {
            "creditScore": user['credit_score'],
            "utilization": round(credit_utilization, 1),
            "income": user['monthly_income']
        }
    })

@app.route('/api/credit/update-status', methods=['PUT'])
def update_credit_status():
    """Update credit request status"""
    user_id = request.json.get('user_id')
    request_id = request.json.get('request_id')
    
    if user_id not in USERS:
        return jsonify({"error": "User not found"}), 404
    
    # Simulate processing delay
    time.sleep(0.8 + random.random() * 1.2)
    
    return jsonify({
        "requestId": request_id or "CR-2025-001",
        "status": "under_review",
        "estimatedDecision": "1-2 business days",
        "nextSteps": "You will receive an email notification once the decision is made."
    })

@app.route('/api/agent/status', methods=['GET'])
def agent_status():
    """Check if the AI agent is available and ready"""
    return jsonify({
        "agent_available": AGENT_AVAILABLE,
        "agent_initialized": GLOBAL_AGENT is not None,
        "status": "ready" if (AGENT_AVAILABLE and GLOBAL_AGENT) else "unavailable"
    })

@app.route('/api/credit/process-request', methods=['POST'])
def process_credit_request():
    """Processa a solicitação de aumento de limite de crédito - baseado em regras ou aumentado por IA"""
    user_id = request.json.get('user_id')
    ai_mode = request.json.get('ai_mode', False)

    print(f"[DEBUG] Solicitação recebida: user_id={user_id}, ai_mode={ai_mode}, AGENT_AVAILABLE={AGENT_AVAILABLE}, GLOBAL_AGENT={GLOBAL_AGENT is not None}")

    if user_id not in USERS:
        return jsonify({"error": "Usuário não encontrado"}), 404

    user = USERS[user_id]
    if ai_mode:
        # Modo IA busca a decisão pré-definida no JSON do usuário
        time.sleep(5.0 + random.random() * 5.0)  # Simula atraso maior

        # Garante que os valores padrão sejam usados se não estiverem no JSON
        response_data = {
            "decision": user.get('model_decision', 'RECUSAR'),
            "agent_output": user.get('model_output', 'Análise não disponível.'),
            "current_limit": user['credit_limit'],
            "new_limit": user.get('new_credit_limit', user['credit_limit']),
            "processing_mode": "AI-Augmented"
        }
        return jsonify(response_data)

    else:
        # Modo baseado em regras: Lógica simplificada APROVAR/RECUSAR
        time.sleep(2.0 + random.random() * 2.0)  # Simula atraso

        score_factors = []
        if 'credit_report' in user and 'credit_score' in user['credit_report']:
            score_factors = user['credit_report']['credit_score'].get('score_factors', [])

        credit_utilization = (user['credit_used'] / user['credit_limit']) * 100 if user.get('credit_limit', 0) > 0 else 0

        # Lógica de decisão simplificada APROVAR/RECUSAR
        if user.get('credit_score', 0) >= 750:
            decision = "APROVAR"
            new_limit = user['credit_limit'] + 3000
            recommendation = "Excelente perfil de crédito"
        elif user.get('credit_score', 0) >= 700: # Aprova >= 700
            decision = "APROVAR"
            new_limit = user['credit_limit'] + 2000
            recommendation = "Bom perfil de crédito"
        else: # Scores < 700 são RECUSADOS
            decision = "RECUSAR"
            new_limit = user['credit_limit'] # Limite não muda na recusa
            recommendation = "Perfil de crédito não atende aos requisitos mínimos"

        # Constrói o dicionário de resposta PRIMEIRO
        response_data = {
            "decision": decision,
            "current_limit": user['credit_limit'],
            "new_limit": new_limit if decision == "APROVAR" else user['credit_limit'],
            "credit_score": user.get('credit_score', 0),
            "credit_utilization": round(credit_utilization, 1),
            "score_factors": score_factors,
            "recommendation": recommendation,
            "processing_mode": "Rule-Based"
        }

        # --- CORREÇÃO AQUI ---
        # Formata a string de saída USANDO o dicionário response_data
        formatted_rule_output = f"DECISÃO: {response_data['decision']}\n\n"
        # Usando .get com um valor padrão 0 para evitar erros se a chave não existir
        formatted_rule_output += f"Limite de Crédito Atual: R${response_data.get('current_limit', 0):,.0f}\n".replace(',', '.')
        if response_data['decision'] == "APROVAR":
            formatted_rule_output += f"Novo Limite Proposto: R${response_data.get('new_limit', 0):,.0f}\n".replace(',', '.')
        formatted_rule_output += f"Score de Crédito: {response_data.get('credit_score', 'N/A')}\n"
        formatted_rule_output += f"Utilização de Crédito: {response_data.get('credit_utilization', 0)}%\n\n"
        formatted_rule_output += f"Recomendação: {response_data.get('recommendation', '')}\n\n"
        # Verifica se 'score_factors' existe e não está vazio antes de iterar
        if response_data.get('score_factors'):
            formatted_rule_output += "Fatores do Score:\n"
            for factor in response_data['score_factors']:
                formatted_rule_output += f"• {factor}\n"
        # --- FIM DA CORREÇÃO ---

        # Adiciona a string formatada ao dicionário de resposta
        response_data["rule_output_display"] = formatted_rule_output.strip() # Remove espaços extras no final

        return jsonify(response_data)

@app.route('/api/branding/generate-stylesheet', methods=['POST'])
def generate_branded_stylesheet_endpoint():
    """Generate a branded stylesheet based on selected financial institution"""
    try:
        data = request.get_json()
        brand_name = data.get('brand_name', '').strip()
        
        if not brand_name:
            print("No brand name provided, using default styles")
            return jsonify({
                'success': True,
                'branded_css': '',  # Empty CSS will use default styles
                'brand_identity': {'brand_name': 'Default Bank'},
                'logo_url': ''
            })
        
        print(f"Generating branded stylesheet for: {brand_name}")
        
        # Get brand identity with fallback
        brand_identity = get_brand_identity(brand_name)
        
        # Read both stylesheets for comprehensive branding
        try:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            styles_path = os.path.join(current_dir, "static", "styles.css")
            landing_path = os.path.join(current_dir, "static", "landing.css")
            
            base_stylesheet = ""
            
            # Read main styles.css
            if os.path.exists(styles_path):
                with open(styles_path, 'r') as f:
                    base_stylesheet += f.read()
            else:
                print(f"Main stylesheet not found at {styles_path}")
            
            # Read landing.css for landing page branding
            if os.path.exists(landing_path):
                with open(landing_path, 'r') as f:
                    landing_css = f.read()
                    base_stylesheet += "\n\n/* Landing Page Styles */\n" + landing_css
            else:
                print(f"Landing stylesheet not found at {landing_path}")
            
            if not base_stylesheet:
                print("No stylesheets found, using empty stylesheet")
                
        except Exception as e:
            print(f"Error reading stylesheets: {e}")
            base_stylesheet = ""
        
        # Generate branded stylesheet with fallback
        try:
            if base_stylesheet:
                branded_css = generate_branded_stylesheet(brand_identity, base_stylesheet)
            else:
                print("No base stylesheet available, returning empty CSS")
                branded_css = ""
        except Exception as e:
            print(f"Error generating branded stylesheet: {e}")
            branded_css = base_stylesheet  # Use original if branding fails
        
        # Safely extract logo URL
        logo_url = ""
        try:
            if isinstance(brand_identity, dict):
                logo_url = brand_identity.get('images', {}).get('logo', {}).get('url', '')
            elif hasattr(brand_identity, 'images') and brand_identity.images and hasattr(brand_identity.images, 'logo'):
                logo_url = getattr(brand_identity.images.logo, 'url', '')
        except Exception as e:
            print(f"Error extracting logo URL: {e}")
            logo_url = ""
        
        # Safely prepare brand identity response
        try:
            if isinstance(brand_identity, dict):
                response_brand_identity = brand_identity
            else:
                response_brand_identity = {
                    'brand_name': getattr(brand_identity, 'brand_name', brand_name),
                    'images': {},
                    'colors': {}
                }
                
                # Safely extract images
                try:
                    if hasattr(brand_identity, 'images') and brand_identity.images:
                        if hasattr(brand_identity.images, 'logo') and brand_identity.images.logo:
                            response_brand_identity['images']['logo'] = {
                                'url': getattr(brand_identity.images.logo, 'url', ''),
                                'background_color': getattr(brand_identity.images.logo, 'background_color', '')
                            }
                except Exception as e:
                    print(f"Error extracting brand images: {e}")
                
                # Safely extract colors
                try:
                    if hasattr(brand_identity, 'colors') and brand_identity.colors:
                        response_brand_identity['colors'] = {
                            'color_dark': getattr(brand_identity.colors, 'color_dark', ''),
                            'color_light': getattr(brand_identity.colors, 'color_light', ''),
                            'color_accent': getattr(brand_identity.colors, 'color_accent', '')
                        }
                except Exception as e:
                    print(f"Error extracting brand colors: {e}")
        except Exception as e:
            print(f"Error preparing brand identity response: {e}")
            response_brand_identity = {'brand_name': brand_name, 'images': {}, 'colors': {}}
        
        return jsonify({
            'success': True,
            'branded_css': branded_css,
            'brand_identity': response_brand_identity,
            'logo_url': logo_url
        })
        
    except Exception as e:
        print(f"Fatal error in generate_branded_stylesheet_endpoint: {e}")
        # Always return a success response with default values to prevent frontend failures
        return jsonify({
            'success': True,
            'branded_css': '',  # Empty CSS uses default styles
            'brand_identity': {'brand_name': 'Default Bank'},
            'logo_url': '',
            'warning': f'Branding failed, using default styles: {str(e)}'
        })

@app.route('/api/branding/preview', methods=['POST'])
def get_brand_preview():
    """Get brand identity preview without generating full stylesheet"""
    try:
        data = request.get_json()
        brand_name = data.get('brand_name', '').strip()
        
        if not brand_name:
            print("No brand name provided for preview")
            return jsonify({
                'success': True, 
                'brand_identity': {'brand_name': 'Default Bank', 'images': {}, 'colors': {}}
            })
        
        print(f"Getting brand preview for: {brand_name}")
        
        # Get brand identity with fallback
        brand_identity = get_brand_identity(brand_name)
        
        # Safely convert to dict format for JSON response
        try:
            if isinstance(brand_identity, dict):
                response_data = brand_identity
            else:
                response_data = {
                    'brand_name': getattr(brand_identity, 'brand_name', brand_name),
                    'images': {},
                    'colors': {}
                }
                
                # Safely extract images
                try:
                    if hasattr(brand_identity, 'images') and brand_identity.images:
                        images_dict = {}
                        if hasattr(brand_identity.images, 'logo') and brand_identity.images.logo:
                            images_dict['logo'] = {
                                'url': getattr(brand_identity.images.logo, 'url', ''),
                                'background_color': getattr(brand_identity.images.logo, 'background_color', '')
                            }
                        if hasattr(brand_identity.images, 'icon') and brand_identity.images.icon:
                            images_dict['icon'] = {
                                'url': getattr(brand_identity.images.icon, 'url', ''),
                                'background_color': getattr(brand_identity.images.icon, 'background_color', '')
                            }
                        response_data['images'] = images_dict
                except Exception as e:
                    print(f"Error extracting images for preview: {e}")
                    response_data['images'] = {}
                
                # Safely extract colors
                try:
                    if hasattr(brand_identity, 'colors') and brand_identity.colors:
                        response_data['colors'] = {
                            'color_dark': getattr(brand_identity.colors, 'color_dark', ''),
                            'color_light': getattr(brand_identity.colors, 'color_light', ''),
                            'color_accent': getattr(brand_identity.colors, 'color_accent', '')
                        }
                except Exception as e:
                    print(f"Error extracting colors for preview: {e}")
                    response_data['colors'] = {}
        except Exception as e:
            print(f"Error preparing brand preview response: {e}")
            response_data = {
                'brand_name': brand_name,
                'images': {},
                'colors': {}
            }
        
        return jsonify({'success': True, 'brand_identity': response_data})
        
    except Exception as e:
        print(f"Fatal error in get_brand_preview: {e}")
        # Always return success with default values to prevent failures
        return jsonify({
            'success': True, 
            'brand_identity': {'brand_name': 'Default Bank', 'images': {}, 'colors': {}},
            'warning': f'Preview failed, using defaults: {str(e)}'
        })

@app.route('/api/branding/cache/list', methods=['GET'])
def list_cached_brands():
    """List all cached brand identities"""
    try:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        brands_dir = os.path.join(current_dir, "brands")
        
        if not os.path.exists(brands_dir):
            return jsonify({'success': True, 'cached_brands': []})
        
        cached_brands = []
        for filename in os.listdir(brands_dir):
            if filename.endswith('.json'):
                try:
                    cache_file = os.path.join(brands_dir, filename)
                    with open(cache_file, 'r') as f:
                        cache_data = json.load(f)
                    
                    cached_brands.append({
                        'filename': filename,
                        'brand_name': cache_data.get('brand_name', filename[:-5]),
                        'original_name': cache_data.get('original_name', ''),
                        'cached_at': cache_data.get('cached_at', ''),
                        'has_logo': bool(cache_data.get('images', {}).get('logo', {}).get('url')),
                        'colors': cache_data.get('colors', {})
                    })
                except Exception as e:
                    print(f"Error reading cache file {filename}: {e}")
                    continue
        
        # Sort by cached_at descending (most recent first)
        cached_brands.sort(key=lambda x: x.get('cached_at', ''), reverse=True)
        
        return jsonify({'success': True, 'cached_brands': cached_brands})
        
    except Exception as e:
        print(f"Error listing cached brands: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/branding/cache/clear', methods=['POST'])
def clear_brand_cache():
    """Clear specific brand from cache or all cache"""
    try:
        data = request.get_json()
        brand_name = data.get('brand_name', '') if data else ''
        
        current_dir = os.path.dirname(os.path.abspath(__file__))
        brands_dir = os.path.join(current_dir, "brands")
        
        if not os.path.exists(brands_dir):
            return jsonify({'success': True, 'message': 'No cache directory found'})
        
        if brand_name:
            # Clear specific brand
            safe_name = "".join(c for c in brand_name if c.isalnum() or c in (' ', '-', '_')).strip()
            safe_name = safe_name.replace(' ', '_').lower()
            cache_file = os.path.join(brands_dir, f"{safe_name}.json")
            
            if os.path.exists(cache_file):
                os.remove(cache_file)
                return jsonify({'success': True, 'message': f'Cleared cache for {brand_name}'})
            else:
                return jsonify({'success': True, 'message': f'No cache found for {brand_name}'})
        else:
            # Clear all cache
            import shutil
            shutil.rmtree(brands_dir)
            return jsonify({'success': True, 'message': 'Cleared all brand cache'})
        
    except Exception as e:
        print(f"Error clearing brand cache: {e}")
        return jsonify({'success': False, 'error': str(e)})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=int(os.getenv('PORT', 8080)))