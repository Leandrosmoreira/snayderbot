#!/bin/bash
# Script para executar o Bot 2 (Market Maker) em modo LIVE

cd "$(dirname "$0")" || exit

# Ativar ambiente virtual
source venv/bin/activate

# Verificar se o ambiente virtual foi ativado
if [ -z "$VIRTUAL_ENV" ]; then
    echo "Erro: Ambiente virtual não foi ativado!"
    exit 1
fi

# Verificar configuração
echo "Verificando configuração..."
DRY_RUN=$(grep "^DRY_RUN=" polymarket_bot/pmpe.env | cut -d'=' -f2)
if [ "$DRY_RUN" = "true" ]; then
    echo "⚠️  AVISO: DRY_RUN=true (modo simulação)"
    echo "   Para modo LIVE, altere para DRY_RUN=false no arquivo pmpe.env"
    read -p "Continuar mesmo assim? (s/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Ss]$ ]]; then
        exit 1
    fi
else
    echo "✓ Modo LIVE ativado (DRY_RUN=false)"
fi

# Executar o bot
echo ""
echo "="*70
echo "INICIANDO BOT 2 (MARKET MAKER) - MODO LIVE"
echo "="*70
echo ""

# Se passou argumentos, usar eles; senão usar padrão (btc)
ASSETS="${1:-btc}"

python -m polymarket_bot --market-maker "$ASSETS"

