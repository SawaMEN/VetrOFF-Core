# Как пользоваться VetrOFF-Core

[Скачать последнюю версию](https://github.com/SawaMEN/VetrOFF-Core/releases/latest) ·
[Сервер](#сервер-linux) · [Клиент](#клиент) · [Готовый профиль](#готовый-профиль) · [Флаги](#команды-и-флаги)

## Установка

Выберите файл для своей платформы. Обозначение `amd64` соответствует x64, а `arm64` — ARM64.

| Платформа | Файл в релизе |
| --- | --- |
| Linux x64 | `vetroff-core-linux-amd64.tar.gz` |
| Linux ARM64 | `vetroff-core-linux-arm64.tar.gz` |
| Windows x64 | `vetroff-core-windows-amd64.exe.tar.gz` |
| macOS Apple Silicon | `vetroff-core-darwin-arm64` |
| macOS Intel | `vetroff-core-darwin-amd64` |

Сверьте хеш загруженного файла с `SHA256SUMS` из релиза. В Linux и Windows распакуйте архив целиком. Оставьте `libcronet.so` или `libcronet.dll` рядом с программой для работы Naive. В macOS библиотека встроена.

Поместите рядом конфигурацию. Для удобства переименуйте программу в `vetroff-core` на Linux и macOS или `vetroff-core.exe` на Windows. В Linux и macOS разрешите запуск и проверьте версию.

```bash
chmod +x ./vetroff-core
./vetroff-core version
```

В PowerShell используйте `./vetroff-core.exe` вместо `./vetroff-core`.

При обновлении с 0.1.2–0.1.4 сохраните копию предыдущей версии с библиотекой, профилями и кешем. Перед перезапуском проверьте профиль командой `./vetroff-core check -c config.json`. Профили Tor в CLI требуют отдельного локального SOCKS5-сервиса Tor на `127.0.0.1:9050`. Если в старом профиле есть относительный `data_directory`, ядро выдаст предупреждение и оставит каталог без изменений. Для сохранения состояния укажите `DataDirectory` в настройках самой службы Tor.

## Сервер Linux

Понадобятся VPS с публичным IP и доступ к терминалу. В примере ниже сервер и клиент используют **Shadowsocks 2022 по TCP**. Для этого варианта домен и сертификат не требуются. [Параметры Shadowsocks](https://sing-box.sagernet.org/configuration/inbound/shadowsocks/)

1. На сервере сгенерируйте ключ командой `openssl rand -base64 16`.
2. В панели VPS и локальном файрволе разрешите входящий **TCP 8443**.
3. Создайте `server.json`. Вместо `YOUR_BASE64_KEY` вставьте сгенерированный ключ. Тот же ключ понадобится на клиенте.

```json
{
  "log": {"level": "info"},
  "inbounds": [
    {
      "type": "shadowsocks",
      "tag": "ss-in",
      "listen": "0.0.0.0",
      "listen_port": 8443,
      "network": "tcp",
      "method": "2022-blake3-aes-128-gcm",
      "password": "YOUR_BASE64_KEY"
    }
  ],
  "outbounds": [{"type": "direct", "tag": "direct"}],
  "route": {"final": "direct"}
}
```

Проверьте конфигурацию и запустите сервер:

```bash
chmod 600 server.json
./vetroff-core check -c server.json
./vetroff-core srun -c server.json
```

`Ctrl+C` останавливает процесс. Для постоянной работы сначала проверьте подключение в терминале, затем установите сервис.

<details>
<summary>Настроить автозапуск через systemd</summary>

Остановите ручной запуск. На Linux с systemd выполните один раз:

```bash
sudo useradd --system --no-create-home --shell /usr/sbin/nologin vetroff
sudo install -m 0755 ./vetroff-core /usr/local/bin/vetroff-core
sudo install -d -o root -g vetroff -m 0750 /etc/vetroff-core
sudo install -o root -g vetroff -m 0640 server.json /etc/vetroff-core/server.json
```

Сохраните файл `/etc/systemd/system/vetroff-core.service`:

```ini
[Unit]
Description=VetrOFF-Core server
After=network-online.target
Wants=network-online.target

[Service]
User=vetroff
Group=vetroff
StateDirectory=vetroff-core
WorkingDirectory=/var/lib/vetroff-core
ExecStart=/usr/local/bin/vetroff-core srun -c /etc/vetroff-core/server.json
Restart=on-failure
RestartSec=3s

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now vetroff-core
sudo systemctl status vetroff-core
sudo journalctl -u vetroff-core -n 50 --no-pager
```

После изменения JSON выполните `sudo systemctl restart vetroff-core`.

</details>

## Клиент

Создайте `client.json` на компьютере. Подставьте **публичный IP сервера** вместо `YOUR_SERVER_IP` и тот же ключ вместо `YOUR_BASE64_KEY`.

```json
{
  "log": {"level": "info"},
  "inbounds": [
    {
      "type": "mixed",
      "tag": "local-proxy",
      "listen": "127.0.0.1",
      "listen_port": 1080
    }
  ],
  "outbounds": [
    {
      "type": "shadowsocks",
      "tag": "server",
      "server": "YOUR_SERVER_IP",
      "server_port": 8443,
      "network": "tcp",
      "method": "2022-blake3-aes-128-gcm",
      "password": "YOUR_BASE64_KEY"
    }
  ],
  "route": {"final": "server"}
}
```

```bash
./vetroff-core check -c client.json
./vetroff-core srun -c client.json
```

В приложении укажите прокси **SOCKS5** `127.0.0.1:1080`. Этот пример направляет через туннель трафик приложений, в которых настроен прокси. Локальный порт оставьте привязанным к `127.0.0.1`.

Проверьте подключение во втором терминале:

```bash
curl --socks5-hostname 127.0.0.1:1080 https://example.com/
```

В PowerShell укажите `curl.exe`. Если запрос зависает, сначала проверьте состояние сервера, доступность TCP 8443 и совпадение ключей. Если занят порт 1080, поменяйте `listen_port` и укажите новый порт в приложении.

## Готовый профиль

Если у вас готовый профиль или URL подписки Hiddify, используйте `run`:

```bash
./vetroff-core run -c profile.txt --in-proxy-port 1080
```

На поддерживаемой системе можно добавить `--system-proxy`, чтобы Core сам выставил системный прокси. Для перехвата системного трафика используйте `--tun` с необходимыми правами и поддержкой TUN. Для готового полного JSON в формате sing-box используйте `srun`, как в примерах выше.

## Команды и флаги

Получить справку от своего бинарника:

```bash
./vetroff-core --help
./vetroff-core srun --help
./vetroff-core run --help
```

| Команда | Где и для чего |
| --- | --- |
| `srun` | Сервер и клиент. Запускает полный JSON sing-box. |
| `check` | Сервер и клиент. Проверяет полный JSON без открытия портов. |
| `run` | Клиент. Запускает профиль или подписку Hiddify. |
| `build` | Собирает JSON из профиля. `-o, --output` сохраняет результат в файл. |
| `health` | Проверяет соединение напрямую или через SOCKS-прокси. |
| `version` | Показывает версию ядра и ревизию sing-box. `-n, --name` выводит только номер версии VetrOFF-Core. |

### Для `srun` и `check`

| Флаг | Назначение |
| --- | --- |
| `-c, --config ФАЙЛ` | Путь к JSON. Можно указать несколько раз. |
| `-C, --config-directory ПАПКА` | Загрузить JSON-файлы из папки. |
| `-D, --directory ПАПКА` | Рабочая папка процесса. Доступен и у других команд. |
| `--disable-color` | Отключить цветной вывод. |
| `-h, --help` | Показать справку по выбранной команде. |

У `srun` адреса, порты и правила задаются в JSON. Флаги `run`, например `--tun`, нельзя передавать в `srun`.

### Для `run` и `build`

| Флаг | Назначение |
| --- | --- |
| `-c, --config ПУТЬ_ИЛИ_URL` | Профиль или подписка. |
| `-d, --hiddify ФАЙЛ` | Дополнительные параметры Hiddify в JSON. |
| `--full-config` | Разрешить включать в итоговую конфигурацию дополнительные теги. |
| `--in-proxy-port ПОРТ` | Локальный порт HTTP/SOCKS, по умолчанию `12334`. |
| `--system-proxy` | Включить системный прокси на поддерживаемой платформе. |
| `--tun` / `--tun-service` | Включить TUN / включить службу TUN при наличии поддержки. |
| `--router` | Режим прозрачного прокси для шлюза Linux. Требуются права root. |
| `--dns-direct` / `--dns-remote` | Адрес прямого и удалённого DNS. |
| `--log` / `--log-level` | Уровень журнала, по умолчанию `warn`. |
| `--web-port` / `--web-secret` | Порт API управления и его секрет. |
| `--fragment`, `--fragment-size`, `--fragment-sleep` | Параметры фрагментации. |
| `--padding`, `--padding-size`, `--mixed-sni-case` | Параметры дополнения пакетов и регистра SNI. |

### Для `health`

`--proxy socks://127.0.0.1:1080` направляет проверку через локальный прокси. `--http`, `--dns` и `--quic` выбирают виды проверки. `--dns-server` задаёт DNS-сервер, `--timeout` задаёт тайм-аут, `-v` и `-vv` добавляют подробности. Для приведённого TCP-примера выберите `--http`:

```bash
./vetroff-core health example.com --http --proxy socks://127.0.0.1:1080 --timeout 15s
```

Список полей JSON для других протоколов есть в [справочнике sing-box](https://sing-box.sagernet.org/configuration/). Доступность конкретного транспорта зависит от сборки Core.
