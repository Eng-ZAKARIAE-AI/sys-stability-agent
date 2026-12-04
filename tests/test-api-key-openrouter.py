import os
import json
import urllib.request
from dotenv import load_dotenv

load_dotenv()

def list_openrouter_models():
    api_key = os.getenv("OPENROUTER_API_KEY")
    
    if not api_key:
        print("❌ Error: OPENROUTER_API_KEY is not set.")
        return

    print("🔑 Fetching supported models from OpenRouter...")
    
    url = "https://openrouter.ai/api/v1/models"
    
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "HTTP-Referer": "https://github.com/pfe-hunter-agent",
            "X-Title": "PFE Hunter Agent"
        }
    )
    
    try:
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode("utf-8"))
            models = data.get("data", [])
            print(f"\n✅ Success! Found {len(models)} available models:\n")
            
            # Afficher les 15 premiers modèles à titre d'exemple
            for idx, model in enumerate(models[:15], 1):
                name = model.get("name", "Unknown")
                mid = model.get("id", "Unknown")
                pricing = model.get("pricing", {})
                prompt_price = float(pricing.get("prompt", 0)) * 1_000_000
                print(f"{idx}. {name}")
                print(f"   ID: {mid}")
                print(f"   Pricing (per 1M tokens): Prompt: ${prompt_price:.2f}\n")
                
            if len(models) > 15:
                print(f"... et {len(models) - 15} autres modèles disponibles.")
                
    except urllib.error.HTTPError as e:
        print(f"\n❌ HTTP Error {e.code}: {e.reason}")
        try:
            print(f"   Details: {e.read().decode('utf-8')}")
        except:
            pass
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")

if __name__ == "__main__":
    list_openrouter_models()