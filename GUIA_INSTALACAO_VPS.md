# 🚀 Guia Completo - Instalação Nautilus Trader Bot na VPS

**Versão**: 1.0
**Data**: 2026-01-24
**Projeto**: Nautilus Trader Market Maker para Polymarket

---

## 📋 Índice

1. [Pré-requisitos](#pré-requisitos)
2. [Opção 1: Instalação Automática](#opção-1-instalação-automática-recomendado)
3. [Opção 2: Instalação Manual](#opção-2-instalação-manual)
4. [Configuração Inicial](#configuração-inicial)
5. [Testando o Bot](#testando-o-bot)
6. [Troubleshooting](#troubleshooting)
7. [Links Úteis](#links-úteis)

---

## Pré-requisitos

### Verificar na VPS:

```bash
# Python 3.10+
python3 --version

# pip
pip3 --version

# Git (opcional)
git --version

# jq (para análise de logs)
sudo apt-get install jq -y  # Ubuntu/Debian
```

### Credenciais Polymarket

Você precisa ter:
- ✅ API Key
- ✅ Secret
- ✅ Passphrase
- ✅ Saldo USDC (para live trading)

**Obter credenciais**: https://polymarket.com/settings/api

---

## Opção 1: Instalação Automática (Recomendado)

### Passo 1: Executar Script de Instalação

```bash
# Na pasta atual do projeto (/home/user/snayderbot)
cd /home/user/snayderbot

# Tornar script executável
chmod +x install_nautilus_vps.sh

# Executar instalação
./install_nautilus_vps.sh
```

**Ou especificar diretório customizado:**

```bash
./install_nautilus_vps.sh /caminho/para/meu/bot
```

**Padrão**: `~/nautilus-polymarket-bot`

### Passo 2: O que o script faz?

- ✅ Cria diretório de instalação
- ✅ Copia todo código do projeto
- ✅ Copia documentação (README, planos)
- ✅ Cria ambiente virtual Python
- ✅ Instala todas dependências (nautilus_trader, etc.)
- ✅ Cria scripts de execução (run_dry.sh, run_live.sh)
- ✅ Cria template .env
- ✅ Cria diretórios de logs e dados
- ✅ Verifica instalação

### Passo 3: Acessar diretório instalado

```bash
cd ~/nautilus-polymarket-bot
ls -la
```

**Estrutura criada:**

```
nautilus-polymarket-bot/
├── venv/                       # Ambiente virtual Python
├── polymarket_bot/             # Código do bot
│   ├── nautilus/              # ✨ Integração Nautilus
│   │   ├── adapters/          # Data + Execution
│   │   ├── strategies/        # Market Maker
│   │   ├── config/            # Risk + Strategy
│   │   ├── core/              # Engine + Sync
│   │   ├── run_nautilus.py    # Entry point
│   │   └── README.md          # Documentação
│   ├── markets.py             # Market Manager
│   ├── trading.py             # Cliente API
│   └── ...
├── config/                     # Configurações
├── logs/                       # Logs (texto + JSONL)
│   └── nautilus/
├── data/                       # Dados históricos
├── .env.template               # Template de credenciais
├── requirements.txt            # Dependências Python
├── QUICKSTART.md              # Guia rápido
├── NAUTILUS_INTEGRATION_PLAN.md
├── IMPLEMENTATION_SUMMARY.md
├── run_dry.sh                 # Script dry-run
├── run_live.sh                # Script live
└── run_conservative.sh        # Script conservador
```

---

## Opção 2: Instalação Manual

### Passo 1: Criar Diretório

```bash
# Escolher local
mkdir -p ~/nautilus-polymarket-bot
cd ~/nautilus-polymarket-bot
```

### Passo 2: Copiar Arquivos

```bash
# Copiar do projeto original
cp -r /home/user/snayderbot/polymarket_bot .
cp -r /home/user/snayderbot/config .
cp /home/user/snayderbot/requirements.txt .
cp /home/user/snayderbot/*.md .

# Criar diretórios
mkdir -p logs/nautilus
mkdir -p data/{raw,processed,trades,results}
```

### Passo 3: Ambiente Virtual

```bash
# Criar venv
python3 -m venv venv

# Ativar
source venv/bin/activate

# Verificar
which python
# Deve mostrar: ~/nautilus-polymarket-bot/venv/bin/python
```

### Passo 4: Instalar Dependências

```bash
# Upgrade pip
pip install --upgrade pip

# Instalar requirements
pip install -r requirements.txt

# Pode demorar 5-10 minutos (nautilus_trader é grande)
```

**Verificar instalação:**

```bash
python -c "import nautilus_trader; print(nautilus_trader.__version__)"
# Deve mostrar: 1.221.0
```

### Passo 5: Criar .env

```bash
cat > .env << 'EOF'
# Polymarket API Configuration
POLYMARKET_API_KEY=your_api_key_here
POLYMARKET_SECRET=your_secret_here
POLYMARKET_PASSPHRASE=your_passphrase_here

# Trading Configuration
DRY_RUN=true
ASSET_LIST=btc,eth,sol
ORDER_SIZE=10.0

# Market Maker Configuration
MM_BASE_SPREAD=0.02
MM_MAX_POSITION=100.0
MM_REQUOTE_INTERVAL=5.0
MM_REQUOTE_THRESHOLD=0.005
EOF

# Editar com suas credenciais
nano .env
```

---

## Configuração Inicial

### 1. Editar Credenciais

```bash
nano .env
```

**Substituir**:
- `your_api_key_here` → Sua API key
- `your_secret_here` → Seu secret
- `your_passphrase_here` → Sua passphrase

**Para live trading**:
- Mudar `DRY_RUN=true` → `DRY_RUN=false`

### 2. Verificar Saldo (opcional)

```bash
source venv/bin/activate

python -c "
from polymarket_bot.trading import get_balance
from polymarket_bot.config import load_settings
print(f'Saldo USDC: \${get_balance(load_settings()):.2f}')
"
```

### 3. Verificar Mercados Ativos

```bash
python -c "
from polymarket_bot.markets import discover_markets
discover_markets().print_status()
"
```

**Output esperado**:
```
==================================================================
15-MINUTE CRYPTO MARKETS STATUS
==================================================================
  ✓ BTC  |    12m 34s | btc-updown-15m-1737340800
  ✓ ETH  |    12m 34s | eth-updown-15m-1737340800
  ✓ SOL  |    12m 34s | sol-updown-15m-1737340800
==================================================================
```

---

## Testando o Bot

### 1. Teste Básico (Dry-Run)

```bash
source venv/bin/activate

# Rodar por 5 minutos
timeout 300 python -m polymarket_bot.nautilus.run_nautilus --dry-run
```

**Output esperado**:
```
======================================================================
POLYMARKET TRADING ENGINE - NAUTILUS TRADER
======================================================================
Mode:          DRY-RUN
Assets:        btc, eth, sol
Base spread:   2.0%
Order size:    $10.00
Max position:  $100.00
======================================================================

Starting Polymarket Trading Engine...
✓ Trading node built
✓ Adapters registered
✓ Strategy created
✓ Market synchronizer started
✓ Trading engine started

✓ Bot running. Press Ctrl+C to stop.

[INFO] QUOTE: BTC-15MIN-1737340800-YES | BID 0.4850 x 20.62 | ASK 0.5150 x 19.42 | Spread: 6.00%
```

### 2. Teste com Scripts

```bash
# Dry-run simples
./run_dry.sh

# Apenas BTC
./run_dry.sh --assets btc

# Spread maior (3%)
./run_dry.sh --spread 0.03

# Modo conservador
./run_conservative.sh

# Debug completo
./run_dry.sh --log-level DEBUG
```

### 3. Verificar Logs

**Logs de texto:**
```bash
tail -f logs/nautilus/trading.log
```

**Logs JSONL:**
```bash
# Ver em tempo real
tail -f logs/nautilus/trades_*.jsonl | jq '.'

# Filtrar apenas quotes
cat logs/nautilus/trades_*.jsonl | jq 'select(.event=="quote")'

# Filtrar apenas fills
cat logs/nautilus/trades_*.jsonl | jq 'select(.event=="fill")'
```

### 4. Análise de Performance

```bash
# Contar eventos
cat logs/nautilus/trades_*.jsonl | jq -r '.event' | sort | uniq -c

# Spread médio
cat logs/nautilus/trades_*.jsonl | \
  jq -r 'select(.event=="quote") | .spread_pct' | \
  awk '{sum+=$1; n++} END {print sum/n "%"}'

# Volume total
cat logs/nautilus/trades_*.jsonl | \
  jq -r 'select(.event=="fill") | .value_usd' | \
  awk '{sum+=$1} END {print "$" sum}'

# Posição final
cat logs/nautilus/trades_*.jsonl | \
  jq -r 'select(.event=="fill") | [.timestamp, .instrument, .position_usd] | @tsv' | \
  tail -10
```

---

## Live Trading (⚠️ CUIDADO)

### Antes de rodar LIVE:

1. ✅ Testou em dry-run por pelo menos 1 hora
2. ✅ Verificou logs e métricas
3. ✅ Tem saldo USDC suficiente (min $50)
4. ✅ Configurou risk limits apropriados
5. ✅ Está monitorando em tempo real

### Rodar Live:

```bash
# Editar .env
nano .env
# Mudar: DRY_RUN=false

# Ou rodar direto
./run_live.sh

# Será solicitada confirmação:
# "Are you sure you want to continue? (yes/no):"
```

### Monitoramento Live:

**Terminal 1** - Bot rodando:
```bash
./run_live.sh
```

**Terminal 2** - Logs em tempo real:
```bash
tail -f logs/nautilus/trading.log
```

**Terminal 3** - Análise JSONL:
```bash
tail -f logs/nautilus/trades_*.jsonl | jq '.'
```

**Terminal 4** - Saldo:
```bash
watch -n 10 'python -c "from polymarket_bot.trading import get_balance; from polymarket_bot.config import load_settings; print(f\"Saldo: \${get_balance(load_settings()):.2f}\")"'
```

---

## Troubleshooting

### Problema 1: ImportError nautilus_trader

**Erro:**
```
ImportError: No module named 'nautilus_trader'
```

**Solução:**
```bash
source venv/bin/activate
pip install nautilus_trader msgspec
```

### Problema 2: No instruments found

**Erro:**
```
[WARNING] No instruments found in cache!
```

**Causa**: Mercados fechados ou não descobertos

**Solução:**
```bash
# Verificar se mercados estão abertos
python -c "from polymarket_bot.markets import discover_markets; discover_markets().print_status()"

# Esperar próximo rollover (mercados abrem a cada 15min)
```

### Problema 3: Orders rejected

**Erro:**
```
Order rejected: not enough balance
```

**Solução:**
```bash
# Verificar saldo
python -c "from polymarket_bot.trading import get_balance; from polymarket_bot.config import load_settings; print(f'Saldo: \${get_balance(load_settings()):.2f}')"

# Reduzir order_size no .env
nano .env
# ORDER_SIZE=5.0  # Menor
```

### Problema 4: Permission denied (Git push)

**Erro:**
```
Permission to Leandrosmoreira/snayderbot.git denied
```

**Causa**: Credenciais Git

**Solução**: Não afeta a instalação. O código já está copiado localmente.

### Problema 5: High CPU usage

**Causa**: Polling muito frequente

**Solução**: Aumentar intervalos em `polymarket_bot/nautilus/core/engine.py`:
```python
settings_dict = {
    "data_update_interval": 2.0,  # 2s em vez de 1s
    "fill_check_interval": 5.0,   # 5s em vez de 2s
}
```

---

## Links Úteis

### Documentação Polymarket
- **API Docs**: https://docs.polymarket.com/
- **Dashboard**: https://polymarket.com/
- **API Settings**: https://polymarket.com/settings/api
- **Markets**: https://polymarket.com/crypto/15M

### Documentação Nautilus Trader
- **GitHub**: https://github.com/nautechsystems/nautilus_trader
- **Docs**: https://nautilustrader.io/docs/latest/
- **Examples**: https://github.com/nautechsystems/nautilus_trader/tree/master/examples
- **Discord**: https://discord.gg/nautilus-trader

### Ferramentas
- **jq (JSON parser)**: https://stedolan.github.io/jq/
- **tmux (multiple terminals)**: https://github.com/tmux/tmux/wiki
- **htop (monitoring)**: https://htop.dev/

### Código Fonte
- **Projeto Original**: `/home/user/snayderbot/`
- **Branch**: `claude/nautilus-trader-exploration-VcMbN`
- **Commits**: 8 commits locais (ver git log)

---

## 🎓 Próximos Passos

### Após Instalação:

1. **Ler documentação**:
   ```bash
   cat QUICKSTART.md
   cat polymarket_bot/nautilus/README.md
   ```

2. **Testar dry-run por 1h**:
   ```bash
   timeout 3600 ./run_dry.sh
   ```

3. **Analisar logs**:
   ```bash
   cat logs/nautilus/trades_*.jsonl | jq '.'
   ```

4. **Ajustar parâmetros** conforme necessário

5. **Quando confortável** → Testar live com $ mínimo

### Melhorias Futuras:

- [ ] Setup como systemd service (rodar em background)
- [ ] Alertas via Telegram/Discord
- [ ] Dashboard Grafana para métricas
- [ ] Backtest com dados históricos
- [ ] Estratégias avançadas (delta hedge, volatility)

---

## 🆘 Suporte

**Problemas com instalação?**
1. Verificar logs: `logs/nautilus/trading.log`
2. Ler QUICKSTART.md
3. Consultar polymarket_bot/nautilus/README.md

**Bugs do Nautilus Trader?**
- Issues: https://github.com/nautechsystems/nautilus_trader/issues
- Discord: https://discord.gg/nautilus-trader

---

## 📝 Checklist Final

Antes de rodar em produção:

- [ ] Python 3.10+ instalado
- [ ] Ambiente virtual criado
- [ ] Todas dependências instaladas
- [ ] Credenciais Polymarket configuradas em .env
- [ ] Testado em dry-run por 1+ hora
- [ ] Logs funcionando corretamente
- [ ] Saldo USDC suficiente (se live)
- [ ] Risk limits configurados apropriadamente
- [ ] Monitoramento em tempo real preparado

---

**🎉 Instalação completa! Bom trading!** 🚀
