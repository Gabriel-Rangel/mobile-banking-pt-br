from typing import Optional

import requests
import json
from databricks_langchain import ChatDatabricks
from pydantic import BaseModel


class BrandIdentityImage(BaseModel):
    url: Optional[str]
    background_color: Optional[str]

class BrandIdentityImages(BaseModel):
    logo: BrandIdentityImage
    icon: BrandIdentityImage
    symbol: BrandIdentityImage

class BrandIdentityColors(BaseModel):
    color_dark: Optional[str]
    color_light: Optional[str]
    color_accent: Optional[str]

class BrandIdentity(BaseModel):
    brand_name: Optional[str]
    images: BrandIdentityImages
    colors: BrandIdentityColors


    def to_string(self) -> str:
        return json.dumps(self.__dict__, indent=2)

    def convert(self, stylesheet: str, model_name: str = 'databricks-meta-llama-3-1-405b-instruct') -> str:
        prompt = f"""You are tasked with customizing a HTML stylesheet file based on brand colors extracted from {self.brand_name}'s website CSS.

                INSTRUCTIONS:
                1. Analyze the content below to identify the brand's color palette
                2. Update the stylesheet content to use colors that match {self.brand_name}'s brand identity
                3. Update the stylesheet content to use images and logos URLs that match {self.brand_name}'s brand identity, ensuring logo size ratio is preserved
                4. Preserve the exact structure and format of the stylesheet
                5. Only modify color values (hex codes, RGB, etc.) - do not change property names, structure, or non-color values
                6. Choose colors that are harmonious and appropriate for the context (primary colors for main elements, secondary for backgrounds, etc.)
                7. Return ONLY the modified stylesheet css content - no explanations or additional text

                BRAND IDENTITY TO USE:
                {self.to_string()}

                STYLESHEET CONTENT TO UPDATE WITH NEW BRAND IDENTITY:
                {stylesheet}

                Please return the updated stylesheet with brand-appropriate colors and logos
                """
        model = ChatDatabricks(endpoint=model_name)
        response = model.invoke(prompt)
        return response.content


def background_color(theme):
    if theme == 'dark':
        return '#A9A9A9'
    else:
        return '#D3D3D3'


class BrandFetcher:

    def __init__(self, api_key: str) -> None:
        self.headers = {
            "Authorization": f"Bearer {api_key}",
        }

    def get_brand_identity(self, brand_name: str):

        brand_id = self._get_brand_id(brand_name)
        request = requests.get(
            url=f"https://api.brandfetch.io/v2/brands/{brand_id}",
            headers=self.headers
        )

        request.raise_for_status()
        resp = request.content
        resp = json.loads(resp)
        brand_name = resp['name']
        icon_src, icon_theme = next(
            ((x['formats'][0]['src'], background_color(x['theme'])) for x in resp['logos'] if x['type'] == 'icon'),
            (None, None))
        logo_src, logo_theme = next(
            ((x['formats'][0]['src'], background_color(x['theme'])) for x in resp['logos'] if x['type'] == 'logo'),
            (None, None))
        symbol_src, symbol_theme = next(
            ((x['formats'][0]['src'], background_color(x['theme'])) for x in resp['logos'] if x['type'] == 'symbol'),
            (None, None))
        color_dark = next((x['hex'] for x in resp['colors'] if x['type'] == 'dark'), None)
        color_light = next((x['hex'] for x in resp['colors'] if x['type'] == 'light'), None)
        color_accent = next((x['hex'] for x in resp['colors'] if x['type'] == 'accent'), None)
        return BrandIdentity(
            brand_name=brand_name,
            images=BrandIdentityImages(
                logo=BrandIdentityImage(url=logo_src, background_color=logo_theme),
                icon=BrandIdentityImage(url=icon_src, background_color=icon_theme),
                symbol=BrandIdentityImage(url=symbol_src, background_color=symbol_theme)
            ),
            colors=BrandIdentityColors(
                color_dark=color_dark,
                color_light=color_light,
                color_accent=color_accent
            )
        )

    def _get_brand_id(self, brand_name: str) -> str:
        request = requests.get(
            url=f"https://api.brandfetch.io/v2/search/{brand_name}",
            headers=self.headers
        )
        request.raise_for_status()
        response = request.content
        response = json.loads(response)
        if len(response) == 0:
            raise Exception(f"Brand name [{brand_name}] not found")
        else:
            return response[0]['brandId']