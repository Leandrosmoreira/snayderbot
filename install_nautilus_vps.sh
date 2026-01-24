#!/bin/bash
# 🚀 Script de Instalação - Nautilus Trader Bot para Polymarket
# Versão: 1.0
# Data: 2026-01-24

set -e  # Exit on error

# Cores para output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}Nautilus Trader Bot - Instalação VPS${NC}"
echo -e "${BLUE}========================================${NC}\n"

# 1. Definir diretório de instalação
INSTALL_DIR="${1:-$HOME/nautilus-polymarket-bot}"

echo -e "${YELLOW}📁 Diretório de instalação:${NC} $INSTALL_DIR"

# 2. Criar diretório
if [ -d "$INSTALL_DIR" ]; then
    echo -e "${YELLOW}⚠️  Diretório já existe. Removendo...${NC}"
    rm -rf "$INSTALL_DIR"
fi

mkdir -p "$INSTALL_DIR"
echo -e "${GREEN}✓ Diretório criado${NC}\n"

# 3. Copiar arquivos do projeto atual
echo -e "${YELLOW}📦 Copiando arquivos do projeto...${NC}"

cd /home/user/snayderbot

# Copiar código principal
cp -r polymarket_bot "$INSTALL_DIR/"
echo -e "${GREEN}✓ Código copiado${NC}"

# Copiar configs
mkdir -p "$INSTALL_DIR/config"
cp -r config/* "$INSTALL_DIR/config/" 2>/dev/null || true
echo -e "${GREEN}✓ Configs copiadas${NC}"

# Copiar documentação
cp NAUTILUS_INTEGRATION_PLAN.md "$INSTALL_DIR/" 2>/dev/null || true
cp IMPLEMENTATION_SUMMARY.md "$INSTALL_DIR/" 2>/dev/null || true
cp README.md "$INSTALL_DIR/" 2>/dev/null || true
echo -e "${GREEN}✓ Documentação copiada${NC}"

# Copiar requirements
cp requirements.txt "$INSTALL_DIR/"
echo -e "${GREEN}✓ Requirements copiado${NC}\n"

# 4. Criar diretórios necessários
cd "$INSTALL_DIR"
mkdir -p logs/nautilus
mkdir -p data/{raw,processed,trades,results}
echo -e "${GREEN}✓ Diretórios criados${NC}\n"

# 5. Criar .env template
cat > "$INSTALL_DIR/.env.template" << 'EOF'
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

echo -e "${GREEN}✓ .env template criado${NC}"
echo -e "${YELLOW}  📝 Edite .env.template e renomeie para .env${NC}\n"

# 6. Criar ambiente virtual Python
echo -e "${YELLOW}🐍 Criando ambiente virtual Python...${NC}"

if command -v python3 &> /dev/null; then
    python3 -m venv venv
    source venv/bin/activate
    echo -e "${GREEN}✓ Ambiente virtual criado${NC}\n"

    # 7. Instalar dependências
    echo -e "${YELLOW}📦 Instalando dependências...${NC}"
    pip install --upgrade pip > /dev/null 2>&1
    pip install -r requirements.txt
    echo -e "${GREEN}✓ Dependências instaladas${NC}\n"
else
    echo -e "${YELLOW}⚠️  Python3 não encontrado. Instale manualmente.${NC}\n"
fi

# 8. Verificar instalação
echo -e "${YELLOW}🔍 Verificando instalação...${NC}"

if python -c "import nautilus_trader; print('Nautilus Trader:', nautilus_trader.__version__)" 2>/dev/null; then
    echo -e "${GREEN}✓ Nautilus Trader instalado corretamente${NC}"
else
    echo -e "${YELLOW}⚠️  Nautilus Trader não encontrado${NC}"
fi

if python -c "from polymarket_bot.nautilus.run_nautilus import main; print('✓ Imports OK')" 2>/dev/null; then
    echo -e "${GREEN}✓ Bot Nautilus OK${NC}"
else
    echo -e "${YELLOW}⚠️  Erro nos imports do bot${NC}"
fi

echo ""

# 9. Criar scripts de execução
cat > "$INSTALL_DIR/run_dry.sh" << 'EOF'
#!/bin/bash
# Roda bot em modo DRY-RUN (simulação)
source venv/bin/activate
python -m polymarket_bot.nautilus.run_nautilus --dry-run "$@"
EOF

cat > "$INSTALL_DIR/run_live.sh" << 'EOF'
#!/bin/bash
# Roda bot em modo LIVE (REAL TRADING - CUIDADO!)
source venv/bin/activate
python -m polymarket_bot.nautilus.run_nautilus --live "$@"
EOF

cat > "$INSTALL_DIR/run_conservative.sh" << 'EOF'
#!/bin/bash
# Roda bot com perfil conservador
source venv/bin/activate
python -m polymarket_bot.nautilus.run_nautilus --dry-run \
    --risk conservative \
    --strategy conservative \
    "$@"
EOF

chmod +x "$INSTALL_DIR"/*.sh
echo -e "${GREEN}✓ Scripts de execução criados${NC}\n"

# 10. Criar README de Quick Start
cat > "$INSTALL_DIR/QUICKSTART.md" << 'EOF'
# 🚀 Quick Start - Nautilus Trader Bot

## 1. Configurar Credenciais

```bash
# Copiar template
cp .env.template .env

# Editar com suas credenciais
nano .env
```

## 2. Ativar Ambiente Virtual

```bash
source venv/bin/activate
```

## 3. Rodar Bot (Dry-Run)

```bash
# Modo simulação
./run_dry.sh

# Ou com Python direto
python -m polymarket_bot.nautilus.run_nautilus --dry-run
```

## 4. Opções Avançadas

```bash
# Apenas BTC
./run_dry.sh --assets btc

# Spread customizado (3%)
./run_dry.sh --spread 0.03

# Modo conservador
./run_conservative.sh

# Debug logs
./run_dry.sh --log-level DEBUG
```

## 5. Live Trading (⚠️ REAL MONEY)

```bash
# Edite .env primeiro: DRY_RUN=false
./run_live.sh
```

## 6. Ver Logs

```bash
# Logs texto
tail -f logs/nautilus/trading.log

# Logs JSONL
tail -f logs/nautilus/trades_*.jsonl | jq '.'
```

## 7. Análise de Performance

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
```

## 📚 Documentação

- `NAUTILUS_INTEGRATION_PLAN.md` - Plano completo
- `IMPLEMENTATION_SUMMARY.md` - Resumo da implementação
- `polymarket_bot/nautilus/README.md` - Guia detalhado

## 🆘 Suporte

- Documentação: `polymarket_bot/nautilus/README.md`
- Issues: https://github.com/nautechsystems/nautilus_trader/issues
EOF

echo -e "${GREEN}✓ QUICKSTART.md criado${NC}\n"

# 11. Resumo final
echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}✅ Instalação Completa!${NC}"
echo -e "${BLUE}========================================${NC}\n"

echo -e "${GREEN}📁 Instalado em:${NC} $INSTALL_DIR\n"

echo -e "${YELLOW}📋 Próximos passos:${NC}"
echo -e "  1. cd $INSTALL_DIR"
echo -e "  2. cp .env.template .env"
echo -e "  3. nano .env  # Configure suas credenciais"
echo -e "  4. source venv/bin/activate"
echo -e "  5. ./run_dry.sh  # Teste em simulação\n"

echo -e "${YELLOW}📖 Documentação:${NC}"
echo -e "  - QUICKSTART.md - Início rápido"
echo -e "  - polymarket_bot/nautilus/README.md - Guia completo"
echo -e "  - NAUTILUS_INTEGRATION_PLAN.md - Plano técnico\n"

echo -e "${GREEN}🎉 Pronto para usar!${NC}\n"
