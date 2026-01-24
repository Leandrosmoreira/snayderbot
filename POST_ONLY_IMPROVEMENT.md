# 🛡️ Melhoria POST-ONLY - Market Maker Strategy

**Data**: 2026-01-24
**Versão**: 1.1

---

## 📋 Resumo da Melhoria

Adicionada **validação POST-ONLY automática** na estratégia Market Maker para garantir:

✅ **Sem taxas de taker** - Todas ordens recebem rebate (maker fee)
✅ **Proteção automática** - Detecta e ajusta ordens que cruzariam o book
✅ **Logs detalhados** - Tracking de ajustes e rejeições
✅ **Estatísticas** - Contador de ordens rejeitadas por cruzamento

---

## ❓ O Que é POST-ONLY?

### Definição

**POST-ONLY** é um tipo de ordem que:
- 🚫 **Nunca cruza o orderbook** (não se torna taker)
- ✅ **Sempre adiciona liquidez** (maker)
- 💰 **Recebe rebate** em vez de pagar taxa

### Como Funciona

```
Orderbook atual:
BID: $0.48
ASK: $0.52

✅ POST-ONLY válido:
- Nosso BID: $0.47 (< $0.52 market ASK) ✓
- Nosso ASK: $0.53 (> $0.48 market BID) ✓

❌ POST-ONLY inválido (cruzaria o book):
- Nosso BID: $0.53 (>= $0.52 market ASK) ✗ REJEITADO
- Nosso ASK: $0.47 (<= $0.48 market BID) ✗ REJEITADO
```

### Por Que Usar?

1. **Economia de custos**
   - Maker fee: -0.01% (recebe rebate)
   - Taker fee: +0.05% (paga taxa)
   - Diferença: 0.06% por trade

2. **Controle de execução**
   - Você decide exatamente a que preço entra
   - Não sofre slippage

3. **Market making profissional**
   - Essencial para estratégias MM
   - Garante que você está fornecendo liquidez

---

## 🔧 O Que Foi Implementado

### 1. Armazenamento do Market Book

```python
# Novo state tracking
self._market_quotes: Dict[InstrumentId, Dict[str, Decimal]] = {}
```

Armazena best bid/ask do mercado para cada instrumento.

### 2. Validação em `on_quote_tick`

```python
# Novo passo no fluxo
# ✨ VALIDATE POST-ONLY: Garantir que não cruza o book
bid_price, ask_price = self._ensure_post_only(
    instrument_id, bid_price, ask_price, tick.bid_price, tick.ask_price
)
```

### 3. Método `_ensure_post_only()`

**Função**: Valida e ajusta preços para garantir POST-ONLY

**Lógica**:
```python
# Validação BID
if our_bid >= market_ask:
    adjusted_bid = market_ask - 0.0001  # 1 tick abaixo

# Validação ASK
if our_ask <= market_bid:
    adjusted_ask = market_bid + 0.0001  # 1 tick acima

# Verificar se ainda é válido
if adjusted_bid >= adjusted_ask:
    return (None, None)  # Rejeitar
```

**Output**:
- `(adjusted_bid, adjusted_ask)` - Preços válidos
- `(None, None)` - Impossível ajustar, quote rejeitado

### 4. Estatísticas e Logs

**Novo contador**:
```python
self._total_rejected_crosses: int = 0  # Ordens que cruzariam o book
```

**Logs de ajuste** (JSONL):
```json
{
  "event": "post_only_adjust",
  "instrument": "BTC-15MIN-1737340800-YES",
  "original_bid": 0.5200,
  "original_ask": 0.5300,
  "adjusted_bid": 0.5199,
  "adjusted_ask": 0.5301,
  "market_bid": 0.4800,
  "market_ask": 0.5200
}
```

**Summary**:
```
STRATEGY SUMMARY:
  Total quotes sent:  1250
  Total fills:        45
  Total requotes:     312
  POST-ONLY rejects:  8  ← NOVO
```

---

## 📊 Exemplos de Uso

### Exemplo 1: Quote Normal (Sem Ajuste)

```
Market book:
BID: $0.48 | ASK: $0.52

Nossa quote calculada:
BID: $0.49 | ASK: $0.51

Validação POST-ONLY:
✓ BID $0.49 < ASK $0.52 (market) → OK
✓ ASK $0.51 > BID $0.48 (market) → OK

Resultado: Quote enviado sem ajuste
```

### Exemplo 2: BID Cruza o Book (Ajustado)

```
Market book:
BID: $0.48 | ASK: $0.50

Nossa quote calculada:
BID: $0.505 | ASK: $0.515

Validação POST-ONLY:
✗ BID $0.505 >= ASK $0.50 (market) → CRUZARIA!

Ajuste automático:
BID: $0.505 → $0.4999 (market ASK - 0.0001)

Validação final:
✓ BID $0.4999 < ASK $0.50 (market) → OK
✓ ASK $0.515 > BID $0.48 (market) → OK

Log:
[WARNING] POST-ONLY: BID ajustado 0.5050 → 0.4999 (cruzaria market ASK 0.5000)
[INFO] ✓ POST-ONLY ajustado: BID 0.4999 | ASK 0.5150

Resultado: Quote enviado com BID ajustado
```

### Exemplo 3: Impossível Ajustar (Rejeitado)

```
Market book:
BID: $0.49 | ASK: $0.51

Nossa quote calculada:
BID: $0.505 | ASK: $0.515

Validação POST-ONLY:
✗ BID $0.505 >= ASK $0.51 (market) → CRUZARIA!

Ajuste automático:
BID: $0.505 → $0.5099 (market ASK - 0.0001)

Validação final:
✗ BID $0.5099 >= ASK $0.515 → SPREAD NEGATIVO!

Log:
[ERROR] POST-ONLY: Spread inválido após ajuste (bid 0.5099 >= ask 0.5150)

Resultado: Quote REJEITADO
Counter: _total_rejected_crosses += 1
```

---

## 🎯 Benefícios

### 1. Economia de Custos

**Antes** (sem POST-ONLY enforcement):
- Algumas ordens cruzavam o book acidentalmente
- Pagava taker fee: +0.05%
- Em 1000 trades: $50 em taxas (assumindo $100/trade)

**Depois** (com POST-ONLY):
- Todas ordens são maker
- Recebe rebate: -0.01%
- Em 1000 trades: -$10 rebate (você RECEBE!)

**Diferença**: $60 economizados em 1000 trades

### 2. Previsibilidade

- Você sempre sabe que está recebendo rebate
- Não há surpresas com taxas de taker
- Melhor controle de P&L

### 3. Proteção Automática

- Não precisa se preocupar com ajustes manuais
- O bot detecta e corrige automaticamente
- Logs detalhados para auditoria

---

## 📈 Métricas e Análise

### Ver Ajustes POST-ONLY nos Logs

```bash
# Filtrar eventos de ajuste
cat logs/nautilus/trades_*.jsonl | jq 'select(.event=="post_only_adjust")'

# Contar ajustes
cat logs/nautilus/trades_*.jsonl | jq -r 'select(.event=="post_only_adjust") | 1' | wc -l

# Ver spread original vs ajustado
cat logs/nautilus/trades_*.jsonl | \
  jq -r 'select(.event=="post_only_adjust") | [.original_bid, .adjusted_bid, .original_ask, .adjusted_ask] | @csv'
```

### Taxa de Ajuste

```python
adjustment_rate = total_rejected_crosses / total_requotes
```

**Interpretação**:
- < 5%: Excelente (spread bem calibrado)
- 5-10%: Bom (alguns ajustes necessários)
- > 10%: Atenção (spread pode estar muito agressivo)

---

## ⚙️ Configuração

### Ajustar Sensibilidade

Se houver muitos ajustes/rejeições:

**Opção 1: Aumentar spread base**
```bash
./run_dry.sh --spread 0.03  # 3% em vez de 2%
```

**Opção 2: Usar preset conservador**
```bash
./run_conservative.sh
# Spread: 3%, mais seguro para POST-ONLY
```

**Opção 3: Editar config**
```python
# polymarket_bot/nautilus/config/strategy.py
base_spread_pct: float = 0.025  # 2.5%
```

---

## 🧪 Testes

### Testar POST-ONLY

```bash
# Rodar por 30 minutos e verificar logs
timeout 1800 ./run_dry.sh --log-level DEBUG

# Verificar ajustes
grep "POST-ONLY" logs/nautilus/trading.log

# Ver estatísticas
grep "POST-ONLY rejects:" logs/nautilus/trading.log | tail -1
```

### Validar JSONL

```bash
# Ver eventos de ajuste
cat logs/nautilus/trades_*.jsonl | \
  jq 'select(.event=="post_only_adjust") | {
    instrument,
    bid_diff: (.adjusted_bid - .original_bid),
    ask_diff: (.adjusted_ask - .original_ask)
  }'
```

---

## 📚 Referências

### Polymarket Fees
- Maker fee: -0.01% (rebate)
- Taker fee: +0.05%
- Docs: https://docs.polymarket.com/fees

### Nautilus Trader
- POST-ONLY orders: `post_only=True` parameter
- Docs: https://nautilustrader.io/docs/latest/

### Código Modificado
- `polymarket_bot/nautilus/strategies/mm_basic.py`
  - Linha 91: `_total_rejected_crosses` counter
  - Linha 184: Store market quotes
  - Linha 211-215: POST-ONLY validation
  - Linha 396-492: `_ensure_post_only()` method

---

## ✅ Checklist de Verificação

Após atualizar:

- [ ] Código atualizado em `mm_basic.py`
- [ ] Testado em dry-run por 30+ minutos
- [ ] Verificado logs de ajuste POST-ONLY
- [ ] Confirmado que `_total_rejected_crosses` está sendo contado
- [ ] Revisado spread se taxa de ajuste > 10%
- [ ] Analisado eventos `post_only_adjust` no JSONL

---

## 🎉 Resultado

Sua estratégia Market Maker agora:
- ✅ Garante **100% maker fees** (rebate)
- ✅ Nunca paga taker fees
- ✅ Ajusta automaticamente quando necessário
- ✅ Logs detalhados para análise
- ✅ Estatísticas de performance

**Economia estimada**: ~0.06% por trade = **$60 por 1000 trades de $100**

---

**Implementado**: 2026-01-24
**Versão**: 1.1
**Status**: ✅ Pronto para produção
