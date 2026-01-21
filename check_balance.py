"""
Script para verificar saldo USDC na conta Polymarket
"""
import sys
from pathlib import Path

# Adicionar o diretório do bot ao path
sys.path.insert(0, str(Path(__file__).parent / "polymarket_bot"))

from dotenv import dotenv_values
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import BalanceAllowanceParams, AssetType
import requests

# Carregar configurações do pmpe.env
env_path = Path(__file__).parent / "polymarket_bot" / "pmpe.env"
config = dotenv_values(env_path)

def get_user_info(user_id):
    """Obter informações do usuário"""
    url = 'https://gamma-api.polymarket.com/public-profile'
    params = {"address": user_id}
    response = requests.get(url, params=params)
    response.raise_for_status()
    return response.json()

def get_usdc_balance():
    """Obter saldo USDC"""
    print("="*60)
    print("VERIFICANDO SALDO POLYMARKET")
    print("="*60)
    
    # Configurações
    host = 'https://clob.polymarket.com'
    chain_id = POLYGON
    address = config.get("FUNDER_ADDRESS")
    key = config.get("PRIVATE_KEY")
    signature_type = int(config.get("SIGNATURE_TYPE", "1"))
    
    print(f"\nEndereço: {address}")
    print(f"Signature Type: {signature_type}")
    
    try:
        # Criar cliente
        print("\n1. Criando cliente e autenticando...")
        client = ClobClient(
            host=host,
            key=key,
            chain_id=chain_id,
            signature_type=signature_type,
            funder=address
        )
        
        # Criar credenciais API
        credentials = client.create_or_derive_api_creds()
        client.set_api_creds(credentials)
        print("   ✓ Autenticação concluída!")
        
        # Obter saldo
        print("\n2. Obtendo saldo USDC...")
        params = BalanceAllowanceParams(
            signature_type=signature_type,
            asset_type=AssetType.COLLATERAL
        )
        balance_info = client.get_balance_allowance(params=params)
        
        balance = int(balance_info.get("balance", 0)) / 10**6
        
        # Obter informações do usuário
        print("\n3. Obtendo informações do usuário...")
        try:
            user_info = get_user_info(address)
            username = user_info.get('name', 'N/A')
            print(f"   ✓ Usuário: {username}")
        except:
            username = "N/A"
        
        # Mostrar resultado
        print("\n" + "="*60)
        print("RESULTADO:")
        print("="*60)
        print(f"Usuário: {username}")
        print(f"Endereço: {address}")
        print(f"Saldo USDC: ${balance:.2f}")
        print("="*60)
        
        return balance
        
    except Exception as e:
        print(f"\n✗ Erro ao obter saldo: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == '__main__':
    balance = get_usdc_balance()

