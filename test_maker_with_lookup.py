"""
Script de teste usando a lógica do bot terauss/Polymarket-trading-bot-15min-BTC
Busca mercado pelo slug e faz trade de teste
"""
import sys
from pathlib import Path
import json
import re
import httpx

sys.path.insert(0, str(Path(__file__).parent / "polymarket_bot"))

from dotenv import dotenv_values
from py_clob_client.client import ClobClient
from py_clob_client.constants import POLYGON
from py_clob_client.clob_types import OrderArgs, OrderType, PartialCreateOrderOptions
from py_clob_client.order_builder.constants import BUY, SELL

# Carregar configurações
env_path = Path(__file__).parent / "polymarket_bot" / "pmpe.env"
config = dotenv_values(env_path)

def fetch_market_from_slug(slug: str):
    """Busca mercado pelo slug usando a mesma lógica do bot terauss"""
    # Remover query params se houver
    slug = slug.split("?")[0]
    url = f"https://polymarket.com/event/{slug}"
    
    print(f"Buscando mercado: {slug}")
    print(f"URL: {url}")
    
    resp = httpx.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
    resp.raise_for_status()

    # Extrair __NEXT_DATA__ JSON payload
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', resp.text, re.DOTALL)
    if not m:
        raise RuntimeError("__NEXT_DATA__ payload not found on page")
    payload = json.loads(m.group(1))

    queries = payload.get("props", {}).get("pageProps", {}).get("dehydratedState", {}).get("queries", [])
    market = None
    for q in queries:
        data = q.get("state", {}).get("data")
        if isinstance(data, dict) and "markets" in data:
            for mk in data["markets"]:
                if mk.get("slug") == slug:
                    market = mk
                    break
        if market:
            break

    if not market:
        raise RuntimeError("Market slug not found in dehydrated state")

    clob_tokens = market.get("clobTokenIds") or []
    outcomes = market.get("outcomes") or []
    if len(clob_tokens) != 2 or len(outcomes) != 2:
        raise RuntimeError("Expected binary market with two clob tokens")

    return {
        "market_id": market.get("id", ""),
        "yes_token_id": clob_tokens[0],
        "no_token_id": clob_tokens[1],
        "outcomes": outcomes,
        "question": market.get("question", ""),
        "start_date": market.get("startDate"),
        "end_date": market.get("endDate"),
    }

def main():
    print("="*60)
    print("TESTE DE TRADE MARKET MAKER")
    print("Usando lógica do bot terauss/Polymarket-trading-bot-15min-BTC")
    print("="*60)
    
    # Slug do mercado - usar mercado ativo atual
    # Buscar mercado ativo automaticamente
    import httpx
    import re
    from datetime import datetime, timezone
    
    print("\n0. Buscando mercado BTC 15min ativo...")
    page_url = "https://polymarket.com/crypto/15M"
    resp = httpx.get(page_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
    pattern = r'btc-updown-15m-(\d+)'
    matches = re.findall(pattern, resp.text)
    
    if matches:
        now_ts = int(datetime.now().timestamp())
        all_ts = sorted((int(ts) for ts in matches), reverse=True)
        open_ts = [ts for ts in all_ts if now_ts < (ts + 900)]
        
        if open_ts:
            slug = f"btc-updown-15m-{open_ts[0]}"
            time_left = ((open_ts[0] + 900) - now_ts) / 60
            print(f"   ✓ Mercado ativo encontrado: {slug} ({time_left:.1f} min restantes)")
        else:
            slug = f"btc-updown-15m-{all_ts[0]}"
            print(f"   ⚠️  Usando mercado mais recente: {slug} (pode estar fechado)")
    else:
        # Fallback para o mercado original
        slug = "btc-updown-15m-1768952700"
        print(f"   Usando mercado padrão: {slug}")
    
    # Buscar mercado pelo slug
    print(f"\n1. Buscando mercado pelo slug: {slug}")
    try:
        market = fetch_market_from_slug(slug)
        print(f"   ✓ Mercado encontrado!")
        print(f"   Pergunta: {market['question']}")
        print(f"   Token YES (Up): {market['yes_token_id']}")
        print(f"   Token NO (Down): {market['no_token_id']}")
        print(f"   Market ID: {market['market_id']}")
    except Exception as e:
        print(f"   ✗ Erro ao buscar mercado: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Configurações - usar os mesmos nomes do bot terauss
    host = 'https://clob.polymarket.com'
    chain_id = POLYGON
    # Tentar diferentes nomes de variáveis
    address = config.get("POLYMARKET_FUNDER") or config.get("FUNDER_ADDRESS")
    key = config.get("POLYMARKET_PRIVATE_KEY") or config.get("PRIVATE_KEY")
    signature_type = int(config.get("POLYMARKET_SIGNATURE_TYPE") or config.get("SIGNATURE_TYPE", "1"))
    
    if not key:
        print("✗ Erro: PRIVATE_KEY ou POLYMARKET_PRIVATE_KEY não encontrado no .env")
        return
    
    if not address and signature_type == 1:
        print("⚠️  Aviso: FUNDER_ADDRESS ou POLYMARKET_FUNDER não encontrado (necessário para signature_type=1)")
    
    print("\n2. Criando cliente...")
    print(f"   Private Key: {'✓' if key else '✗'}")
    print(f"   Funder: {address if address else '(não definido)'}")
    print(f"   Signature Type: {signature_type}")
    
    # Usar .strip() como no bot terauss
    client = ClobClient(
        host=host,
        key=key.strip() if key else key,
        chain_id=chain_id,
        signature_type=signature_type,
        funder=address.strip() if address else None
    )
    
    print("3. Autenticando...")
    credentials = client.create_or_derive_api_creds()
    client.set_api_creds(credentials)
    print("   ✓ Autenticação OK")
    
    # Obter orderbook
    print("\n4. Obtendo orderbook...")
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
    order_size = max(float(config.get("ORDER_SIZE", "5")), 5.0)  # Mínimo 5
    
    print(f"\n5. Criando ordem BID (Market Maker):")
    print(f"   Preço: ${bid_price:.4f}")
    print(f"   Tamanho: {order_size} shares (mínimo: 5)")
    print(f"   Lado: BUY")
    print(f"   Token: {market['yes_token_id']}")
    
    try:
        order_args = OrderArgs(
            price=bid_price,
            size=order_size,
            side=BUY,
            token_id=market['yes_token_id']
        )
        
        # NÃO usar neg_risk=True - causa "invalid signature" nesta conta
        # Testar sem neg_risk primeiro
        print("\n6. Assinando ordem (L1)...")
        print(f"   OrderArgs: price={bid_price}, size={order_size}, side=BUY")
        print(f"   Options: neg_risk=False (sem neg_risk)")
        signed_bid = client.create_order(order_args)  # SEM options
        print(f"   ✓ Ordem assinada com sucesso")
        
        print("7. Enviando ordem (L2)...")
        result_bid = client.post_order(signed_bid, OrderType.GTC)
        
        print("\n" + "="*60)
        print("RESULTADO:")
        print("="*60)
        print(json.dumps(result_bid, indent=2))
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

