"""
Script para verificar se a conta tem trading habilitado no Polymarket
"""
import sys
from pathlib import Path
import requests

sys.path.insert(0, str(Path(__file__).parent / "polymarket_bot"))

from dotenv import dotenv_values
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import BalanceAllowanceParams, AssetType

# Carregar configurações
env_path = Path(__file__).parent / "polymarket_bot" / "pmpe.env"
config = dotenv_values(env_path)

def check_trading_permissions():
    print("="*70)
    print("VERIFICAÇÃO DE PERMISSÕES DE TRADING NO POLYMARKET")
    print("="*70)
    
    private_key = config.get("PRIVATE_KEY", "").strip()
    funder_address = config.get("FUNDER_ADDRESS", "").strip()
    signature_type = int(config.get("SIGNATURE_TYPE", "1"))
    
    print("\n1. VERIFICANDO CONFIGURAÇÃO:")
    print(f"   Funder Address: {funder_address}")
    print(f"   Signature Type: {signature_type}")
    
    # Criar cliente
    print("\n2. CRIANDO CLIENTE E AUTENTICANDO...")
    try:
        client = ClobClient(
            host="https://clob.polymarket.com",
            key=private_key,
            chain_id=POLYGON,
            signature_type=signature_type,
            funder=funder_address
        )
        
        credentials = client.create_or_derive_api_creds()
        client.set_api_creds(credentials)
        print("   ✓ Cliente criado e autenticado")
        print(f"   API Key: {credentials.api_key[:20]}...")
    except Exception as e:
        print(f"   ✗ Erro ao criar cliente: {e}")
        return
    
    # Verificar saldo
    print("\n3. VERIFICANDO SALDO (indica acesso à conta):")
    try:
        params = BalanceAllowanceParams(
            asset_type=AssetType.COLLATERAL,
            signature_type=signature_type
        )
        result = client.get_balance_allowance(params)
        
        if isinstance(result, dict):
            balance_raw = result.get("balance", "0")
            balance_wei = float(balance_raw)
            balance_usdc = balance_wei / 1_000_000
            print(f"   ✓ Saldo: ${balance_usdc:.6f} USDC")
            if balance_usdc > 0:
                print(f"   ✓ Conta tem fundos disponíveis")
            else:
                print(f"   ⚠️  Conta sem fundos")
        else:
            print(f"   ⚠️  Resposta inesperada: {result}")
    except Exception as e:
        print(f"   ✗ Erro ao verificar saldo: {e}")
    
    # Tentar obter informações da conta via API pública
    print("\n4. VERIFICANDO INFORMAÇÕES DA CONTA VIA API:")
    try:
        # Tentar obter informações do usuário
        url = f"https://clob.polymarket.com/user"
        headers = {
            "Authorization": f"Bearer {credentials.api_key}",
        }
        response = requests.get(url, headers=headers)
        
        if response.status_code == 200:
            user_data = response.json()
            print(f"   ✓ Informações da conta obtidas")
            print(f"   Dados: {user_data}")
        elif response.status_code == 401:
            print(f"   ⚠️  Não autorizado (401) - pode indicar problema com credenciais")
        elif response.status_code == 403:
            print(f"   ⚠️  Acesso negado (403) - pode indicar restrições na conta")
        else:
            print(f"   ⚠️  Status: {response.status_code}")
            print(f"   Resposta: {response.text[:200]}")
    except Exception as e:
        print(f"   ⚠️  Não foi possível verificar via API pública: {e}")
    
    # Tentar obter ordens abertas (indica permissão de trading)
    print("\n5. VERIFICANDO ORDENS ABERTAS (teste de permissão de trading):")
    try:
        orders = client.get_orders()
        print(f"   ✓ Conseguiu acessar ordens")
        if isinstance(orders, list):
            print(f"   Ordens encontradas: {len(orders)}")
            if len(orders) > 0:
                print(f"   ✓ Conta tem ordens (trading está funcionando)")
        else:
            print(f"   Resposta: {orders}")
    except Exception as e:
        error_str = str(e).lower()
        if "unauthorized" in error_str or "401" in error_str:
            print(f"   ✗ Não autorizado - conta pode não ter permissão de trading")
        elif "forbidden" in error_str or "403" in error_str:
            print(f"   ✗ Acesso negado - conta pode estar bloqueada ou restrita")
        else:
            print(f"   ⚠️  Erro: {e}")
    
    # Verificar se consegue acessar o orderbook (leitura)
    print("\n6. TESTANDO ACESSO AO ORDERBOOK (leitura):")
    try:
        # Usar um token conhecido
        test_token = "21738059844451231740048426568164882802004559718632332710277201837831251522755"
        orderbook = client.get_order_book(test_token)
        print(f"   ✓ Consegue ler orderbook (leitura OK)")
    except Exception as e:
        error_str = str(e).lower()
        if "404" in error_str:
            print(f"   ⚠️  Orderbook não encontrado (mercado pode estar fechado)")
        else:
            print(f"   ⚠️  Erro: {e}")
    
    print("\n" + "="*70)
    print("RESUMO:")
    print("="*70)
    print("Se você conseguiu:")
    print("  ✓ Ver saldo → Conta está acessível")
    print("  ✓ Ver ordens → Permissão de leitura OK")
    print("  ✗ Criar ordem → Problema de permissão de escrita/trading")
    print("\nSe todas as verificações falharam:")
    print("  → Conta pode estar bloqueada ou sem permissões")
    print("  → Verifique manualmente no site do Polymarket")
    print("="*70)
    
    print("\n" + "="*70)
    print("VERIFICAÇÃO MANUAL NO POLYMARKET:")
    print("="*70)
    print("1. Acesse: https://polymarket.com")
    print("2. Faça login na sua conta")
    print("3. Vá em Settings (Configurações)")
    print("4. Verifique se há alguma mensagem sobre:")
    print("   - Trading habilitado/desabilitado")
    print("   - Restrições na conta")
    print("   - KYC/Verificação pendente")
    print("5. Tente criar uma ordem manualmente no site:")
    print("   - Vá para um mercado ativo")
    print("   - Tente fazer uma ordem de compra/venda")
    print("   - Se funcionar no site mas não no bot, pode ser problema de API")
    print("6. Verifique seu perfil:")
    print(f"   - Acesse: https://polymarket.com/@{funder_address}")
    print("   - Veja se há alguma mensagem de aviso")
    print("="*70)

if __name__ == '__main__':
    check_trading_permissions()

