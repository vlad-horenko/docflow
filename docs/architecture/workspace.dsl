/*
 * DocFlow — архітектурна модель C4 (Architecture as Code, Structurizr DSL).
 * Одна модель — три подання: System Context (рівень 1), Container (рівень 2)
 * та Deployment (фізичне подання моделі 4+1).
 *
 * Рендеринг у PNG:  docs/architecture/render.sh
 */
workspace "DocFlow" "Сервіс електронного документообігу для малих підприємств" {

    model {
        employee = person "Працівник" "Реєструє документи та подає їх на погодження"
        approver = person "Керівник" "Погоджує або відхиляє документи, переглядає статистику"
        devops = person "DevOps-інженер" "Розгортає систему, стежить за її станом, реагує на сповіщення"

        telegram = softwareSystem "Telegram Bot API" "Доставка сповіщень про збої черговому інженеру" "External"
        github = softwareSystem "GitHub" "Репозиторій коду, конвеєр CI/CD (GitHub Actions), реєстр образів (GHCR)" "External"

        docflow = softwareSystem "DocFlow" "Реєстрація документів, маршрут погодження, реєстр і статистика для кожної організації-орендаря" {
            spa = container "Односторінковий застосунок" "Інтерфейс користувача: реєстр документів, форми, дії погодження" "JavaScript, React 19, Vite" "Browser"
            web = container "Веб-сервер" "Віддає статичні файли SPA; зворотний проксі для /api; єдина точка входу" "Nginx 1.31 (unprivileged)"
            api = container "API-сервіс" "Бізнес-логіка: організації, документи, скінченний автомат статусів, аудит; метрики /metrics" "Python 3.13, FastAPI, SQLAlchemy"
            db = container "База даних" "Організації, документи, журнал подій погодження" "PostgreSQL 17" "Database"
            cache = container "Кеш" "Кеш автентифікації орендарів і статистики (TTL 30–300 с)" "Redis 8" "Cache"
        }

        observability = softwareSystem "Платформа спостережуваності" "Збирання метрик, дашборди, правила сповіщень" {
            prometheus = container "Prometheus" "Опитує /metrics (pull), зберігає часові ряди, обчислює правила сповіщень" "Prometheus 3"
            exporters = container "Експортери" "Метрики хоста, контейнерів і синтетична перевірка HTTP" "node-exporter, cAdvisor, blackbox-exporter"
            alertmanager = container "Alertmanager" "Групує сповіщення та надсилає їх у канали доставки" "Alertmanager 0.35"
            grafana = container "Grafana" "Дашборд RED / USE / контейнери" "Grafana 13"
        }

        # ---- Зв'язки: рівень контексту ----
        employee -> docflow "Реєструє документи, подає на погодження" "HTTPS"
        approver -> docflow "Погоджує / відхиляє документи" "HTTPS"
        devops -> github "Надсилає зміни (Pull Request), запускає розгортання" "HTTPS, Git"
        devops -> observability "Переглядає дашборди та сповіщення" "HTTPS через SSH-тунель"
        github -> docflow "Розгортає нові версії (CD)" "SSH, Ansible"
        observability -> docflow "Збирає метрики, перевіряє доступність" "HTTP"
        observability -> telegram "Надсилає сповіщення про збої" "HTTPS"
        telegram -> devops "Доставляє сповіщення" "Push"

        # ---- Зв'язки: рівень контейнерів ----
        employee -> spa "Працює з документами" "Браузер"
        approver -> spa "Погоджує документи" "Браузер"
        web -> spa "Віддає статичні файли застосунку" "HTTPS"
        spa -> web "Викликає REST API /api/v1" "JSON/HTTPS, заголовок X-API-Key"
        web -> api "Проксіює запити /api, /healthz, /readyz" "HTTP/1.1, порт 8000"
        api -> db "Читає та записує дані" "PostgreSQL protocol (psycopg 3), порт 5432"
        api -> cache "Кешує довідкові дані та статистику" "RESP, порт 6379"

        prometheus -> api "Опитує /metrics кожні 15 с" "HTTP"
        prometheus -> exporters "Опитує метрики хоста й контейнерів" "HTTP"
        exporters -> web "Синтетична перевірка GET /readyz" "HTTP"
        prometheus -> alertmanager "Передає активні сповіщення" "HTTP"
        alertmanager -> telegram "sendMessage" "HTTPS"
        grafana -> prometheus "Запити PromQL" "HTTP"
        devops -> grafana "Переглядає дашборд" "HTTPS через SSH-тунель"
        github -> api "Доставляє образи api та web з GHCR (docker compose pull)" "SSH, Ansible"

        # ---- Розгортання (Deployment View) ----
        production = deploymentEnvironment "Production" {
            deploymentNode "Пристрій користувача" "" "ПК або смартфон" {
                deploymentNode "Веб-браузер" "" "Chrome, Firefox, Safari" {
                    spaInstance = containerInstance spa
                }
            }

            deploymentNode "GitHub (SaaS)" "" "github.com" {
                runner = infrastructureNode "GitHub Actions runner" "Виконує CI (lint, тести, Trivy, збірка) та CD (Ansible)" "ubuntu-24.04"
                registry = infrastructureNode "GitHub Container Registry" "Незмінні образи api та web із тегом VERSION-SHA" "ghcr.io"
            }

            deploymentNode "Хмарний провайдер / локальний гіпервізор" "Створюється Terraform" "AWS eu-central-1 або Docker Engine (локально)" {
                deploymentNode "Приватна мережа" "VPC + публічна підмережа" "10.20.0.0/16" {
                    firewall = infrastructureNode "Firewall" "Вхідні: 22 (SSH, лише адміністратор), 80, 443. Решта заборонено" "Security Group + ufw"
                    deploymentNode "docflow-prod-01" "Налаштовується Ansible" "Ubuntu Server 24.04 LTS, 2 vCPU, 4 ГБ RAM" {
                        deploymentNode "Docker Engine" "Docker Compose, проєкт docflow" "Docker 29" {
                            deploymentNode "frontend-net" "Публічний сегмент" "bridge" {
                                webInstance = containerInstance web
                                apiInstance = containerInstance api
                            }
                            deploymentNode "backend-net" "Внутрішній сегмент без виходу назовні" "bridge, internal" {
                                dbInstance = containerInstance db
                                cacheInstance = containerInstance cache
                            }
                            deploymentNode "monitoring-net" "Сегмент моніторингу; інтерфейси лише на 127.0.0.1" "bridge" {
                                prometheusInstance = containerInstance prometheus
                                exportersInstance = containerInstance exporters
                                alertmanagerInstance = containerInstance alertmanager
                                grafanaInstance = containerInstance grafana
                            }
                        }
                        volume = infrastructureNode "Іменовані томи" "db-data, prometheus-data, grafana-data" "Docker volume"
                    }
                }
            }

            firewall -> webInstance "Пропускає HTTP/HTTPS" "TCP 80/443"
            runner -> registry "Публікує образи" "docker push"
            runner -> firewall "Розгортає реліз" "SSH 22, Ansible"
            dbInstance -> volume "Зберігає дані" "файлова система"
        }
    }

    views {
        systemContext docflow "C4-L1-SystemContext" "Рівень 1. Контекст системи DocFlow" {
            include *
            include devops telegram
            autoLayout tb 300 200
        }

        container docflow "C4-L2-Container" "Рівень 2. Контейнери системи DocFlow" {
            include *
            include prometheus exporters alertmanager grafana
            include devops telegram
            exclude github
            autoLayout tb 280 180
        }

        deployment * production "Deployment-Production" "Подання розгортання (4+1): середовище Production" {
            include *
            autoLayout tb 250 150
        }

        styles {
            element "Person" {
                shape Person
                background #0b4884
                color #ffffff
            }
            element "Software System" {
                background #1168bd
                color #ffffff
            }
            element "External" {
                background #8a8a8a
                color #ffffff
            }
            element "Container" {
                background #438dd5
                color #ffffff
            }
            element "Browser" {
                shape WebBrowser
            }
            element "Database" {
                shape Cylinder
            }
            element "Cache" {
                shape Cylinder
            }
            element "Infrastructure Node" {
                background #f4d06f
                color #000000
            }
        }
    }
}
