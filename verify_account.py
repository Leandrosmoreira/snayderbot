"""
Script de diagnóstico para verificar se a chave privada corresponde à conta com fundos
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "polymarket_bot"))

from dotenv import dotenv_values
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import BalanceAllowanceParams, AssetType
import requests

# Carregar configurações
env_path = Path(__file__).parent / "polymarket_bot" / "pmpe.env"
config = dotenv_values(env_path)

def get_address_from_private_key(private_key: str):
    """Obtém o endereço da carteira a partir da chave privada"""
    from eth_account import Account
    account = Account.from_key(private_key)
    return account.address

def get_balance_via_api(funder_address: str):
    """Obtém saldo diretamente da API do Polymarket"""
    try:
        url = f"https://clob.polymarket.com/balance"
        params = {"funder": funder_address}
        response = requests.get(url, params=params)
        if response.status_code == 200:
            data = response.json()
            # Procurar por USDC balance
            for item in data:
                if item.get('asset', {}).get('token_id') == 'COLLATERAL':
                    balance_wei = float(item.get('balance', 0))
                    return balance_wei / 1_000_000  # USDC tem 6 decimais
        return None
    except Exception as e:
        print(f"   Erro ao buscar via API pública: {e}")
        return None

def main():
    print("="*70)
    print("VERIFICAÇÃO DE CONTA E CHAVE PRIVADA")
    print("="*70)
    
    # Obter variáveis
    private_key = config.get("PRIVATE_KEY") or config.get("POLYMARKET_PRIVATE_KEY", "")
    funder_address = config.get("FUNDER_ADDRESS") or config.get("POLYMARKET_FUNDER", "")
    signature_type = int(config.get("SIGNATURE_TYPE") or config.get("POLYMARKET_SIGNATURE_TYPE", "1"))
    
    print("\n1. VERIFICANDO CONFIGURAÇÃO:")
    print(f"   Private Key: {'✓ Definida' if private_key else '✗ Não definida'}")
    if private_key:
        print(f"   Tamanho: {len(private_key)} caracteres")
        print(f"   Formato: {'✓ Correto (começa com 0x)' if private_key.startswith('0x') else '⚠️  Não começa com 0x'}")
    
    print(f"   Funder Address: {funder_address if funder_address else '✗ Não definido'}")
    print(f"   Signature Type: {signature_type}")
    
    if not private_key:
        print("\n✗ ERRO: Private key não encontrada no arquivo .env")
        return
    
    # Obter endereço da carteira (signer address)
    print("\n2. OBTENDO ENDEREÇO DA CARTEIRA (SIGNER):")
    try:
        signer_address = get_address_from_private_key(private_key)
        print(f"   Signer Address: {signer_address}")
    except Exception as e:
        print(f"   ✗ Erro ao obter endereço: {e}")
        return
    
    # Verificar se funder e signer são diferentes (para signature_type=1)
    if signature_type == 1:
        print("\n3. VERIFICANDO FUNDER vs SIGNER (signature_type=1):")
        if funder_address:
            funder_lower = funder_address.lower()
            signer_lower = signer_address.lower()
            if funder_lower == signer_lower:
                print("   ⚠️  AVISO: FUNDER_ADDRESS é igual ao SIGNER_ADDRESS!")
                print("   Para signature_type=1 (Magic.link), eles devem ser DIFERENTES.")
                print("   O FUNDER_ADDRESS deve ser o proxy wallet do Polymarket.")
            else:
                print("   ✓ FUNDER_ADDRESS é diferente do SIGNER_ADDRESS (correto)")
        else:
            print("   ✗ ERRO: FUNDER_ADDRESS não definido (necessário para signature_type=1)")
    
    # Criar cliente e testar saldo
    print("\n4. TESTANDO SALDO COM SIGNATURE_TYPE=0 (EOA direto):")
    try:
        client_eoa = ClobClient(
            host="https://clob.polymarket.com",
            key=private_key.strip(),
            chain_id=POLYGON,
            signature_type=0,
            funder=None
        )
        
        credentials_eoa = client_eoa.create_or_derive_api_creds()
        client_eoa.set_api_creds(credentials_eoa)
        
        params = BalanceAllowanceParams(
            asset_type=AssetType.COLLATERAL,
            signature_type=0
        )
        result_eoa = client_eoa.get_balance_allowance(params)
        
        if isinstance(result_eoa, dict):
            balance_raw = result_eoa.get("balance", "0")
            balance_wei = float(balance_raw)
            balance_usdc = balance_wei / 1_000_000
            print(f"   Saldo (signature_type=0): ${balance_usdc:.6f} USDC")
        else:
            print(f"   Resposta inesperada: {result_eoa}")
    except Exception as e:
        print(f"   ✗ Erro: {e}")
    
    # Testar com signature_type=1
    print("\n5. TESTANDO SALDO COM SIGNATURE_TYPE=1 (Magic.link):")
    if not funder_address:
        print("   ⚠️  FUNDER_ADDRESS não definido, pulando teste")
    else:
        try:
            client_magic = ClobClient(
                host="https://clob.polymarket.com",
                key=private_key.strip(),
                chain_id=POLYGON,
                signature_type=1,
                funder=funder_address.strip()
            )
            
            credentials_magic = client_magic.create_or_derive_api_creds()
            client_magic.set_api_creds(credentials_magic)
            
            params = BalanceAllowanceParams(
                asset_type=AssetType.COLLATERAL,
                signature_type=1
            )
            result_magic = client_magic.get_balance_allowance(params)
            
            if isinstance(result_magic, dict):
                balance_raw = result_magic.get("balance", "0")
                balance_wei = float(balance_raw)
                balance_usdc = balance_wei / 1_000_000
                print(f"   Saldo (signature_type=1): ${balance_usdc:.6f} USDC")
                
                if balance_usdc > 0:
                    print(f"   ✓✓✓ CONTA COM FUNDOS ENCONTRADA! ✓✓✓")
                    print(f"   Saldo disponível: ${balance_usdc:.2f} USDC")
                else:
                    print(f"   ⚠️  Saldo zero - verifique se os fundos estão na conta correta")
            else:
                print(f"   Resposta inesperada: {result_magic}")
        except Exception as e:
            print(f"   ✗ Erro: {e}")
            import traceback
            traceback.print_exc()
    
    # Tentar obter saldo via API pública
    if funder_address:
        print("\n6. VERIFICANDO SALDO VIA API PÚBLICA:")
        balance_api = get_balance_via_api(funder_address)
        if balance_api is not None:
            print(f"   Saldo via API: ${balance_api:.6f} USDC")
        else:
            print("   ⚠️  Não foi possível obter saldo via API pública")
    
    # Verificar proxy wallet no Polymarket
    print("\n7. VERIFICAÇÃO FINAL:")
    print(f"   Signer Address (da chave privada): {signer_address}")
    print(f"   Funder Address (configurado): {funder_address if funder_address else 'N/A'}")
    
    if signature_type == 1 and funder_address:
        print("\n   Para verificar o proxy wallet correto:")
        print("   1. Acesse: https://polymarket.com/@SEU_USUARIO")
        print("   2. Copie o endereço mostrado na página")
        print("   3. Compare com o FUNDER_ADDRESS configurado")
        print("   4. Eles devem ser IGUAIS para funcionar corretamente")
    
    print("\n" + "="*70)
    print("DIAGNÓSTICO COMPLETO")
    print("="*70)

if __name__ == '__main__':
    main()

