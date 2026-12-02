# VetrOFF-Core

Консольное VPN-ядро на базе Hiddify Core, sing-box и ray2sing. Проект собирает эти компоненты в один исполняемый файл.

**[Скачать VetrOFF-Core 0.1.0](https://github.com/SawaMEN/VetrOFF-Core/releases/tag/v0.1.0)**

| Система | Архитектуры |
| --- | --- |
| Linux | x64, ARM64 |
| macOS | Apple Silicon, Intel |
| Windows | x64 |

## Быстрый старт

Скачайте файл для своей системы и подготовьте конфигурацию sing-box в JSON. На Linux x64 запуск выглядит так:

```bash
chmod +x vetroff-core-linux-amd64
./vetroff-core-linux-amd64 version
./vetroff-core-linux-amd64 srun -c config.json
```

Контрольные суммы файлов опубликованы в `SHA256SUMS` на странице релиза.

## Сборка из исходников

Понадобятся Git, Bash, Make, Go 1.27.3 и `sha256sum`. Скрипт сам загрузит закреплённые версии исходников и применит патчи.

```bash
git clone https://github.com/SawaMEN/VetrOFF-Core.git
cd VetrOFF-Core
bash scripts/build.sh
```

Готовый файл появится в папке `dist/`.
