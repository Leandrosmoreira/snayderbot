"""
Script de teste para fazer um trade de market maker
"""
import sys
from pathlib import Path

# Adicionar o diretório do bot ao path
sys.path.insert(0, str(Path(__file__).parent / "polymarket_bot"))

from dotenv import dotenv_values
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import OrderArgs, OrderType
from py_clob_client.order_builder.constants import BUY, SELL
import requests
import json

# Carregar configurações
env_path = Path(__file__).parent / "polymarket_bot" / "pmpe.env"
config = dotenv_values(env_path)

def get_current_btc_market():
    """Buscar mercado BTC 15min ativo"""
    print("Buscando mercado BTC 15min ativo...")
    
    from datetime import datetime, timezone
    
    # Buscar eventos recentes e verificar se estão abertos
    url = 'https://gamma-api.polymarket.com/events'
    params = {"limit": 300}
    response = requests.get(url, params=params)
    events = response.json()
    
    now = datetime.now(timezone.utc)
    
    for event in events:
        if event.get('markets'):
            for market in event['markets']:
                question = market.get('question', '')
                if 'Bitcoin Up or Down' in question:
                    # Verificar se está ativo e não fechado
                    if market.get('active', False) and not market.get('closed', False):
                        # Verificar data de término
                        end_date_str = market.get('endDate') or event.get('endDate')
                        if end_date_str:
                            try:
                                end_date = datetime.fromisoformat(end_date_str.replace('Z', '+00:00'))
                                if end_date > now:
                                    tokens = json.loads(market['clobTokenIds']) if isinstance(market.get('clobTokenIds'), str) else market.get('clobTokenIds')
                                    if tokens and len(tokens) >= 2:
                                        return {
                                            'question': question,
                                            'yes_token_id': tokens[0],
                                            'no_token_id': tokens[1],
                                            'event_id': event.get('id')
                                        }
                            except:
                                pass
    
    # Se não encontrou mercado ativo, usar qualquer mercado BTC recente para teste
    print("   Nenhum mercado ativo encontrado, usando mercado recente para teste...")
    for event in events[:50]:
        if event.get('markets'):
            for market in event['markets']:
                question = market.get('question', '')
                if 'Bitcoin Up or Down' in question:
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
    print("TESTE DE TRADE MARKET MAKER")
    print("="*60)
    
    # Configurações
    host = 'https://clob.polymarket.com'
    chain_id = POLYGON
    address = config.get("FUNDER_ADDRESS")
    key = config.get("PRIVATE_KEY")
    signature_type = int(config.get("SIGNATURE_TYPE", "1"))
    
    print(f"\n1. Criando cliente...")
    client = ClobClient(
        host=host,
        key=key,
        chain_id=chain_id,
        signature_type=signature_type,
        funder=address
    )
    
    print("2. Criando credenciais API...")
    credentials = client.create_or_derive_api_creds()
    client.set_api_creds(credentials)
    print("   ✓ Autenticação OK")
    
    # Usar token_id conhecido que já funcionou antes
    print("\n3. Usando token_id conhecido para teste...")
    # Token do mercado "Bitcoin Up or Down - January 19, 9:45PM-10:00PM ET"
    known_token_id = "52528333954666216066649367493805245855560237507390819355264414172656757061204"
    
    market = {
        'question': 'Bitcoin Up or Down - January 19, 9:45PM-10:00PM ET (TESTE)',
        'yes_token_id': known_token_id,
        'no_token_id': None,
        'event_id': '173577'
    }
    
    print(f"   Token YES: {market['yes_token_id']}")
    
    # Obter orderbook para ver preços atuais
    print("\n4. Obtendo orderbook...")
    mid_price = 0.50  # Preço padrão
    bids = []
    asks = []
    
    try:
        orderbook = client.get_order_book(market['yes_token_id'])
        bids = orderbook.get('bids', [])
        asks = orderbook.get('asks', [])
        
        if bids:
            best_bid = bids[0]
            print(f"   Melhor BID: ${best_bid.get('price', 'N/A')} x {best_bid.get('size', 'N/A')}")
        if asks:
            best_ask = asks[0]
            print(f"   Melhor ASK: ${best_ask.get('price', 'N/A')} x {best_ask.get('size', 'N/A')}")
        
        # Calcular mid price
        if bids and asks:
            mid_price = (float(bids[0].get('price', 0)) + float(asks[0].get('price', 0))) / 2
            print(f"   Mid Price: ${mid_price:.4f}")
        else:
            print("   ⚠️  Sem orderbook disponível, usando preço médio $0.50")
    except Exception as e:
        print(f"   ⚠️  Orderbook não disponível (mercado pode estar fechado): {e}")
        print("   Usando preço médio $0.50 para teste...")
    
    # Criar quotes (spread de 2%)
    spread = 0.02
    
    bid_price = round(mid_price - (spread / 2), 4)
    ask_price = round(mid_price + (spread / 2), 4)
    order_size = float(config.get("ORDER_SIZE", "2"))
    
    print(f"\n5. Criando ordens Market Maker:")
    print(f"   BID: ${bid_price:.4f} x {order_size} shares (comprar)")
    print(f"   ASK: ${ask_price:.4f} x {order_size} shares (vender)")
    
    # Criar ordem BID (BUY)
    print(f"\n6. Enviando ordem BID...")
    try:
        bid_order = OrderArgs(
            price=bid_price,
            size=order_size,
            side=BUY,
            token_id=market['yes_token_id']
        )
        
        signed_bid = client.create_order(bid_order)
        result_bid = client.post_order(signed_bid, OrderType.GTC)
        
        if result_bid.get('success'):
            print(f"   ✓ Ordem BID criada!")
            print(f"   Order ID: {result_bid.get('orderID', 'N/A')}")
            print(f"   Status: {result_bid.get('status', 'N/A')}")
        else:
            print(f"   ✗ Erro ao criar ordem BID: {result_bid.get('errorMsg', 'Unknown error')}")
            print(f"   Resposta completa: {result_bid}")
            return
    except Exception as e:
        print(f"   ✗ Erro ao criar ordem BID: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Aguardar um pouco antes de criar a ASK
    import time
    time.sleep(1)
    
    # Criar ordem ASK (SELL)
    print(f"\n7. Enviando ordem ASK...")
    try:
        ask_order = OrderArgs(
            price=ask_price,
            size=order_size,
            side=SELL,
            token_id=market['yes_token_id']
        )
        
        signed_ask = client.create_order(ask_order)
        result_ask = client.post_order(signed_ask, OrderType.GTC)
        
        if result_ask.get('success'):
            print(f"   ✓ Ordem ASK criada!")
            print(f"   Order ID: {result_ask.get('orderID', 'N/A')}")
            print(f"   Status: {result_ask.get('status', 'N/A')}")
        else:
            print(f"   ✗ Erro ao criar ordem ASK: {result_ask.get('errorMsg', 'Unknown error')}")
            print(f"   Resposta completa: {result_ask}")
    except Exception as e:
        print(f"   ✗ Erro ao criar ordem ASK: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "="*60)
    print("RESULTADO:")
    print("="*60)
    print(f"BID Order: {result_bid.get('orderID', 'N/A')} - {result_bid.get('status', 'N/A')}")
    print(f"ASK Order: {result_ask.get('orderID', 'N/A')} - {result_ask.get('status', 'N/A')}")
    print("="*60)

if __name__ == '__main__':
    main()

