# PrintMonitor

**Sistema de monitoramento de impressoras 3D**

## Sobre o projeto

O PrintMonitor é um projeto desenvolvido em Python e Django com o objetivo de criar uma plataforma web para monitoramento e gerenciamento de impressões 3D.

A aplicação utilizará a API do OctoPrint para obter informações da impressora e apresentá-las em um dashboard de fácil visualização.

Inicialmente, o projeto será desenvolvido e testado com uma Creality Ender 3 V3 SE conectada ao OctoPrint.

## Objetivos

O principal objetivo é centralizar informações importantes sobre o funcionamento da impressora, permitindo acompanhar impressões e consultar dados sem precisar acessar diretamente a interface do OctoPrint.

## Funcionalidades planejadas

- **Monitoramento em tempo real:** acompanhar o status da impressora.
- **Temperaturas:** visualizar as temperaturas do bico e da mesa.
- **Progresso da impressão:** acompanhar o percentual concluído e o tempo restante.
- **Histórico de impressões:** registrar trabalhos realizados e seus respectivos resultados.
- **Controle de custos:** estimar o consumo de filamento e o custo de cada impressão.
- **Notificações:** receber alertas sobre conclusão, interrupções e problemas durante as impressões.

As funcionalidades serão implementadas gradualmente, conforme a evolução do projeto.

## Tecnologias utilizadas

- Python
- Django
- Django REST Framework
- PostgreSQL
- HTML, CSS e JavaScript
- API do OctoPrint
- Docker

## Coleta periódica

Copie `.env.example` para `.env`, informe o endereço do OctoPrint e sua chave de API
local, e ajuste `MONITORING_INTERVAL` (em segundos). O padrão é 30 segundos. Não
versione o arquivo `.env`.

Para exibir a webcam no dashboard, configure `OCTOPRINT_CAMERA_STREAM_URL` com a
URL de stream definida na instalação do OctoPrint. O PrintMonitor exibe esse stream
por um endpoint same-origin de streaming. O backend só aceita uma URL HTTP(S) sem
credenciais no mesmo host do OctoPrint e repassa os dados em blocos; isso permite
acesso pelo Tailscale sem exigir que o navegador resolva o hostname interno da
câmera. Se a variável estiver vazia ou inválida, o painel mostra a câmera como não
configurada. O indicador ativo confirma que o navegador recebeu uma imagem; não
substitui um teste visual da webcam real.

## Notificações

O coletor cria notificações para mudanças observadas de conexão e impressão. A API
fica em `/api/monitoring/notifications/`, com paginação, detalhe, contagem de não
lidas e ações para marcar uma ou todas como lidas. O dashboard atualiza a lista a
cada ciclo normal de monitoramento. Cancelamento e falha de impressão só são
registrados quando aparecem explicitamente no estado atual retornado pelo OctoPrint.

O envio de e-mails é opcional. Configure `NOTIFICATION_EMAIL_ENABLED=true`, os
destinatários em `NOTIFICATION_EMAIL_RECIPIENTS` separados por vírgula, as variáveis
SMTP `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER` e `EMAIL_HOST_PASSWORD`, além de
TLS e remetente quando necessário. A coleta apenas coloca envios na fila local; rode
`python manage.py send_notification_emails` em um processo agendado separado para
enviar pendências. Falhas ficam registradas sem interromper o coletor; use
`--retry-failed` para tentar novamente envios marcados como falhos.

Ao iniciar o servidor de desenvolvimento com `python manage.py runserver`, o
PrintMonitor inicia o coletor periódico como processo filho e o encerra quando o
servidor para. Assim, as temperaturas, o estado da impressora e o trabalho atual
continuam sendo atualizados durante a sessão do site.

Para executar o coletor em primeiro plano sem o servidor web:

```bash
python manage.py run_monitoring_collector
```

Interrompa com `Ctrl+C`. A saída de logs vai para o console e para
`logs/printmonitor.log`. Uma segunda instância do comando é recusada enquanto a
primeira mantiver o lock em `logs/monitoring-collector.lock`. O comando existente
`python manage.py collect_printer_data` continua disponível para uma coleta única.

Em implantação Linux, mantenha o comando periódico sob `systemd` ou outro supervisor
de processos para iniciar junto com o serviço e reiniciar após falhas. Exemplo de
unidade `printmonitor-collector.service` (ajuste usuário e caminhos):

```ini
[Unit]
Description=PrintMonitor periodic printer collector
After=network-online.target

[Service]
Type=simple
User=printmonitor
WorkingDirectory=/path/to/PrintMonitor
ExecStart=/path/to/PrintMonitor/.venv/bin/python manage.py run_monitoring_collector
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Após instalar a unidade, use `systemctl enable --now printmonitor-collector` para
iniciar e habilitar no boot; `systemctl stop printmonitor-collector` para interromper;
`systemctl status printmonitor-collector` e `journalctl -u printmonitor-collector -f`
para verificar estado e logs. Falhas de comunicação são registradas e o processo
continua tentando nos ciclos seguintes.

O histórico só recebe `completed_at` quando o trabalho atinge 100% de progresso. A
API REST de consulta do OctoPrint não fornece eventos `PrintCancelled` e `PrintFailed`
ao coletor atual; nesses casos o sistema mantém o estado observado e não classifica o
trabalho como concluído sem evidência.

## Arquitetura inicial

O projeto será dividido em aplicações Django, cada uma com responsabilidades específicas:

| Aplicação | Responsabilidade |
|---|---|
| `core` | Página inicial e funcionalidades gerais |
| `printer` | Dados e configurações da impressora |
| `monitoring` | Monitoramento e processamento de informações |

## Acesso

O sistema será desenvolvido inicialmente para uma única impressora, com acesso pela rede local e possibilidade de acesso remoto através do Tailscale.

## Status do desenvolvimento

**Em desenvolvimento — versão 0.1.0**

Atualmente, o projeto está na fase de estruturação inicial, configuração do ambiente Django e organização da arquitetura.

## Objetivo futuro

A longo prazo, a proposta é transformar o PrintMonitor em uma ferramenta open source, permitindo que outros usuários de impressoras 3D possam utilizá-la, contribuir com seu desenvolvimento e adaptar suas funcionalidades às próprias necessidades.
