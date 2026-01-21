"""
Script para fazer um trade de teste no mercado específico
"""
import sys
from pathlib import Path
import requests
import json

sys.path.insert(0, str(Path(__file__).parent / "polymarket_bot"))

from dotenv import dotenv_values
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import OrderArgs, OrderType
from py_clob_client.order_builder.constants import BUY

# Carregar configurações
env_path = Path(__file__).parent / "polymarket_bot" / "pmpe.env"
config = dotenv_values(env_path)

def find_market_by_slug():
    """Buscar mercado pelo slug btc-updown-15m-1768951800"""
    print("Buscando mercado: Bitcoin Up or Down - January 20, 6:30PM-6:45PM ET")
    print("="*60)
    
    # Buscar eventos recentes
    url = 'https://gamma-api.polymarket.com/events'
    params = {"limit": 1000}
    resp = requests.get(url, params=params)
    events = resp.json()
    
    print(f"Verificando {len(events)} eventos...")
    
    for event in events:
        if event.get('markets'):
            for market in event['markets']:
                question = market.get('question', '')
                # Procurar pelo mercado específico
                if 'Bitcoin Up or Down' in question and '6:30PM-6:45PM' in question:
                    tokens = json.loads(market['clobTokenIds']) if isinstance(market.get('clobTokenIds'), str) else market.get('clobTokenIds')
                    if tokens and len(tokens) >= 2:
                        return {
                            'question': question,
                            'yes_token_id': tokens[0],
                            'no_token_id': tokens[1],
                            'event_id': event.get('id')
                        }
    
    return None

def main():
    print("="*60)
    print("TESTE DE ORDEM MARKET MAKER")
    print("="*60)
    
    # Buscar mercado
    market = find_market_by_slug()
    if not market:
        print("\n✗ Mercado não encontrado")
        print("   Tentando buscar qualquer mercado BTC recente...")
        
        # Buscar qualquer mercado BTC recente
        url = 'https://gamma-api.polymarket.com/events'
        params = {"limit": 200}
        resp = requests.get(url, params=params)
        events = resp.json()
        
        for event in events:
            if event.get('markets'):
                for m in event['markets']:
                    q = m.get('question', '')
                    if 'Bitcoin Up or Down' in q:
                        tokens = json.loads(m['clobTokenIds']) if isinstance(m.get('clobTokenIds'), str) else m.get('clobTokenIds')
                        if tokens:
                            market = {
                                'question': q,
                                'yes_token_id': tokens[0],
                                'no_token_id': tokens[1] if len(tokens) > 1 else None,
                                'event_id': event.get('id')
                            }
                            print(f"✓ Usando mercado: {q}")
                            break
                if market:
                    break
        
        if not market:
            print("✗ Nenhum mercado BTC encontrado")
            return
    
    print(f"\n✓ Mercado encontrado: {market['question']}")
    print(f"  Token YES: {market['yes_token_id']}")
    
    # Configurações
    host = 'https://clob.polymarket.com'
    chain_id = POLYGON
    address = config.get("FUNDER_ADDRESS")
    key = config.get("PRIVATE_KEY")
    signature_type = int(config.get("SIGNATURE_TYPE", "1"))
    
    print("\n1. Criando cliente...")
    client = ClobClient(
        host=host,
        key=key,
        chain_id=chain_id,
        signature_type=signature_type,
        funder=address
    )
    
    print("2. Autenticando...")
    credentials = client.create_or_derive_api_creds()
    client.set_api_creds(credentials)
    print("   ✓ Autenticação OK")
    
    # Obter orderbook
    print("\n3. Obtendo orderbook...")
    mid_price = 0.50
    try:
        orderbook = client.get_order_book(market['yes_token_id'])
        bids = orderbook.get('bids', [])
        asks = orderbook.get('asks', [])
        
        if bids:
            print(f"   Melhor BID: ${bids[0].get('price', 'N/A')} x {bids[0].get('size', 'N/A')}")
        if asks:
            print(f"   Melhor ASK: ${asks[0].get('price', 'N/A')} x {asks[0].get('size', 'N/A')}")
        
        if bids and asks:
            mid_price = (float(bids[0].get('price', 0)) + float(asks[0].get('price', 0))) / 2
            print(f"   Mid Price: ${mid_price:.4f}")
    except Exception as e:
        print(f"   ⚠️  Orderbook não disponível: {e}")
        print("   Usando preço médio $0.50")
    
    # Criar ordem BID (Market Maker)
    spread = 0.02
    bid_price = round(mid_price - (spread / 2), 4)
    order_size = float(config.get("ORDER_SIZE", "2"))
    
    print(f"\n4. Criando ordem BID (Market Maker):")
    print(f"   Preço: ${bid_price:.4f}")
    print(f"   Tamanho: {order_size} shares")
    print(f"   Lado: BUY")
    print(f"   Token: {market['yes_token_id']}")
    
    try:
        bid_order = OrderArgs(
            price=bid_price,
            size=order_size,
            side=BUY,
            token_id=market['yes_token_id']
        )
        
        print("\n5. Assinando ordem (L1)...")
        signed_bid = client.create_order(bid_order)
        
        print("6. Enviando ordem (L2)...")
        result_bid = client.post_order(signed_bid, OrderType.GTC)
        
        print("\n" + "="*60)
        print("RESULTADO:")
        print("="*60)
        print(result_bid)
        print("="*60)
        
        if result_bid.get('success'):
            print(f"\n✓✓✓ ORDEM CRIADA COM SUCESSO! ✓✓✓")
            print(f"  Order ID: {result_bid.get('orderID', 'N/A')}")
            print(f"  Status: {result_bid.get('status', 'N/A')}")
            print(f"  Preço: ${bid_price:.4f}")
            print(f"  Tamanho: {order_size} shares")
        else:
            print(f"\n✗ Erro: {result_bid.get('errorMsg', 'Unknown error')}")
            
    except Exception as e:
        print(f"\n✗ Erro ao criar ordem: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    main()

