# Automação Zabbix para Microsoft Teams

Este projeto integra alertas do Zabbix com o Microsoft Teams, permitindo monitorar eventos e enviar notificações organizadas em tempo real.

---

## 1. Requisitos

* Python 3.8+
* Acesso à API do Zabbix
* Webhook configurado no Microsoft Teams

---

## 2. Instalação

1. Navegue até o diretório do projeto:

```bash
cd c:/Users/felipe.msantos/Downloads/RPA/Version
```

2. Instale as dependências:

```bash
pip install -r requirements.txt
```

---

## 3. Configuração

No arquivo `Seg.env`, configure:

* `ZABBIX_URL` → URL do servidor Zabbix
* `API_TOKEN` → Token de API
* `TEAMS_WEBHOOK` → URL do webhook do Teams

### Exemplo:

```env
ZABBIX_URL=https://seu-zabbix/api_jsonrpc.php
API_TOKEN=seu_token_aqui
TEAMS_WEBHOOK=https://outlook.office.com/webhook/...
```

---

## 4. Execução

Execute o script principal:

```bash
python Automacao_ZABBIX6.py
```

O script roda continuamente em loop, monitorando eventos no Zabbix.

---

## 5. Funcionalidades

* Filtro por severidade: `Average`, `High`, `Disaster`
* Disparo apenas após 10 minutos de evento ativo
* Agrupamento de incidentes por host
* Controle de reincidência
* Evita alertas duplicados
* Integração com Microsoft Teams (Webhook)
* Retry automático com backoff em falhas
* Monitoramento contínuo (loop)
* Logs locais detalhados

---

## 6. Parâmetros ajustáveis

No código principal:

* `TEMPO_MINIMO_ALERTA` → Tempo mínimo para alerta (segundos)
* `JANELA_BUSCA` → Tempo de busca no Zabbix
* `INTERVALO_VERIFICACAO` → Intervalo entre execuções

---

## 7. Estrutura do projeto

```
.
├── Automacao_ZABBIX6.py
├── Seg.env
├── eventos_enviados.txt
├── hosts_notificados.txt
├── requirements.txt
└── monitorizacao_zabbix.log
```

---

## 8. Dicas de uso

* Execute como serviço no Windows ou Task Scheduler
* Valide o webhook antes de usar em produção
* Ajuste tempos para evitar flapping
* Monitore os logs para diagnóstico

---

## 9. Manutenção

* Atualize o token da API periodicamente
* Revise logs regularmente
* Ajuste parâmetros conforme ambiente

---

## 10. Autor

Felipe Moreira
