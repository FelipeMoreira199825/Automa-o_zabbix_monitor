#=======================
# Desenvolvido por: [Felipe Moreira]
# Descrição: Bot que monitora problemas no Zabbix e envia alertas para o Microsoft Teams
# =======================

import os
import time
import logging
import requests
import urllib3
from pyzabbix import ZabbixAPI
from dotenv import load_dotenv
from datetime import datetime

#===============================
# CONFIGURACAO DE LOGS
#===============================

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - [%(funcName)s] %(message)s',
    handlers=[logging.FileHandler("monitorizacao_zabbix.log"), logging.StreamHandler()]
)

#===============================
# CARREGAR VARIAVEIS DE AMBIENTE
#===============================

load_dotenv('Seg.env')
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# ===============================
# CONFIGURACOES
# ===============================


ZABBIX_URL     = os.getenv("ZABBIX_URL")
API_TOKEN      = os.getenv("API_TOKEN")
TEAMS_WEBHOOK  = os.getenv("TEAMS_WEBHOOK")

TEMPO_MINIMO_ALERTA   = 10 * 60 
INTERVALO_VERIFICACAO = 3* 30 
ARQUIVO_EVENTOS       = "eventos_enviados.txt"
ARQUIVO_HOSTS_DIA     = "hosts_notificados.txt" 
MAPA_SEVERIDADE = {3: "Average", 4: "High", 5: "Disaster"}
GRUPOS_MONITORADOS = ["Chesf", "Furnas", "Eletrosul", "Eletronorte", "Eletrobras"]

#===============================
# FUNCOES DE PERSISTÊNCIA 
#===============================


def carregar_hosts_notificados():
    if os.path.exists(ARQUIVO_HOSTS_DIA):
        mtime = datetime.fromtimestamp(os.path.getmtime(ARQUIVO_HOSTS_DIA)).date()
        if mtime < datetime.now().date():
            try:
                os.remove(ARQUIVO_HOSTS_DIA)
                return set()
            except:
                return set()
        with open(ARQUIVO_HOSTS_DIA, "r") as f:
            return set(line.strip() for line in f if line.strip())
    return set()

#===============================
#SALVAR HOST NOTIFICADO PARA EVITAR ALERTAS REPETIDOS NO MESMO DIA
#===============================

def salvar_host_notificado(hostname):
    with open(ARQUIVO_HOSTS_DIA, "a") as f:
        f.write(f"{hostname}\n")

#===============================
# CARREGAR EVENTOS ENVIADOS PARA EVITAR REPETIÇÃO
# ===============================

def conectar_zabbix():
    zapi = ZabbixAPI(ZABBIX_URL)
    zapi.session.verify = False 
    zapi.login(api_token=API_TOKEN)
    return zapi

#==============================
# OBTER IDS DOS GRUPOS MONITORADOS
#============================== 


def obter_ids_dos_grupos(zapi):
    ids = []
    for nome in GRUPOS_MONITORADOS:
        grupos = zapi.hostgroup.get(output=["groupid"], search={"name": nome}, startSearch=True)
        ids.extend([g["groupid"] for g in grupos])
    return ids

#===============================
# PROCESSAR PROBLEMAS E ENVIAR ALERTAS PARA O TEAMS
#===============================

def processar(zapi, historico, hosts_ja_avisados):
    logging.info("Iniciando varredura de hoje...")
    
    group_ids = obter_ids_dos_grupos(zapi)
    if not group_ids: return

    inicio_do_dia = int(datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp())

    problemas = zapi.problem.get(
        output=["eventid", "name", "clock", "objectid", "severity"],
        groupids=group_ids,
        acknowledged=0, 
        severities=[3, 4, 5],
        time_from=inicio_do_dia
    )
    
    #==============================
    # DICIONÁRIO PARA AGRUPAR ALERTAS POR HOST
    #==============================

    agora = time.time()
    agrupados = {}

    for p in problemas:
        ev_id = p["eventid"]
        if ev_id in historico: continue

        duracao = agora - int(p["clock"])
        if duracao < TEMPO_MINIMO_ALERTA: continue

        trigger = zapi.trigger.get(
            triggerids=p["objectid"],
            selectHosts=["host", "hostid"],
            selectGroups=["name"]
        )
        #==============================
        # SE O TRIGGER NÃO TIVER HOSTS OU GRUPOS ASSOCIADOS, IGNORA O PROBLEMA
        #============================== 
       
        if not trigger or not trigger[0].get("hosts"): continue
        
        h_info = trigger[0]["hosts"][0]
        host_id = h_info["hostid"]
        hostname = h_info['host']

        # ===============================
        # VERIFICAR SE O HOST ESTÁ EM MANUTENÇÃO    
        # ===============================
        
        host_details = zapi.host.get(hostids=host_id, output=["maintenance_status"])
        if host_details and host_details[0].get("maintenance_status") == "1":
            continue

        if host_id not in agrupados:
            interfaces = zapi.host.get(hostids=host_id, selectInterfaces=["ip"])
            ip = interfaces[0]["interfaces"][0]["ip"] if (interfaces and interfaces[0].get("interfaces")) else "N/A"
            cliente = trigger[0]["groups"][0]["name"]
        
        # =================================
         # DADOS FIXOS DO HOST      
        # =================================

            agrupados[host_id] = {
                "cliente": cliente,
                "hostname": hostname,
                "ip": ip,
                "incidentes": [],
                "eventos_ids": [],
                "inicio": time.strftime("%d/%m/%Y %H:%M: %S", time.localtime(int(p["clock"]))),
                "severidade": MAPA_SEVERIDADE.get(int(p['severity']), 'Average'),
                "link": f"{ZABBIX_URL}/tr_events.php?triggerid={p['objectid']}&eventid={ev_id}"
            }
       
        # ================================
        # AGRUPAR INCIDENTES DO MESMO HOST   
        # ================================ 
     
        agrupados[host_id]["incidentes"].append(f"- {p['name']}")
        agrupados[host_id]["eventos_ids"].append(ev_id)

    for host_id, dados in agrupados.items():
        hostname = dados["hostname"]
        lista_incidentes = "\n".join(dados["incidentes"])
        
        if hostname in hosts_ja_avisados:
           
    # ================================
     # MENSAGEM DE REINCIDÊNCIA (MESMO HOST E MESMO INCIDENTE)
     # ================================
            msg = (
                f"🔄 **REINCIDÊNCIA: {hostname}**\n\n"
                f"O host voltou a apresentar o incidente:\n"
                f"{lista_incidentes}\n\n"
               
            )
        else:
        # ================================      
        # MENSAGEM DE ALERTA INICIAL
        # ================================

            msg = (
                f" **ALERTA: SEM ATENDIMENTO (+10 MIN)**\n\n"
                f"**INFORMAÇÕES DO HOST:**\n"
                f"Cliente: {dados['cliente']}\n"
                f"Hostname: {hostname}\n"
                f"IP: {dados['ip']}\n\n"
                f"**DETALHAMENTO DO INCIDENTE:**\n"
                f"Incidente: {lista_incidentes}\n\n"
                f"Início: {dados['inicio']}\n"
                f"Severidade: {dados['severidade']}\n\n"
                f"Link: {dados['link']}"
               
              
            )

        # ================================
        # MARCAR HOST COMO AVISADO PARA EVITAR ALERTAS REPETIDOS NO
        # MESMO DIA
        # ================================

            salvar_host_notificado(hostname)
            hosts_ja_avisados.add(hostname)

        try:
            res = requests.post(TEAMS_WEBHOOK, json={"text": msg, "textFormat": "markdown"}, timeout=15)
            if res.status_code == 200:
                logging.info(f"Alerta enviado: {hostname}")
                with open(ARQUIVO_EVENTOS, "a") as f:
                    for eid in dados["eventos_ids"]:
                        historico.add(eid)
                        f.write(f"{eid}\n")
        except Exception as e:
            logging.error(f"Falha ao enviar para o Teams: {e}")

# ================================
# VERSÃO ATUALIZADA COM THREADS PARA ENVIO ASSÍNCRONO
# ===============================

if __name__ == "__main__":
    logging.info("=== Monitoramento Zabbix Online ===")
    try:
        zapi_link = conectar_zabbix()
        
        if os.path.exists(ARQUIVO_EVENTOS):
            with open(ARQUIVO_EVENTOS, "r") as f:
                lista_negra = set(line.strip() for line in f if line.strip())
        else:
            lista_negra = set()

        hosts_avisados_hoje = carregar_hosts_notificados()

        while True:
            processar(zapi_link, lista_negra, hosts_avisados_hoje)
            time.sleep(INTERVALO_VERIFICACAO)
            
    except Exception as e:
        logging.critical(f"Erro fatal: {e}")





        #  Inserir intermitência (mesmo host com o mesmo incidente
        # inserir formatação markdown para melhorar a visualização no Teams - ✅
        # Todo insidente que for detectado, e sendo desastre, enviar uma mensagem de alerta para o Teams, independente do tempo do incidente. - ✅
        