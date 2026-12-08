# Памятка: VPN + DNS + Chrome DoH (что реально помогло)

Дата: 2026-12-08. Система: Linux Mint 22.3 (Cinnamon), Chrome 158.0.8127.107, VPN — Happ (happd + xray, tun-соединение `happ-xray`).

## Задача

В тестах browserleaks.com/dns и ipleak.net показывалась «Россия, Москва», а в футере Google — «Россия, г. Тверь». Требовалось убрать Россию из всех тестов. Ползунок «Использовать безопасный DNS» в Chrome не включался (серая настройка).

## Итог: три независимые причины, три разных фикса

| # | Что было | Что помогло | Статус |
|---|----------|-------------|--------|
| 1 | DNS Wi-Fi шёл на роутер 192.168.0.1 мимо VPN | Смена DNS в NetworkManager на 1.1.1.1 + `ignore-auto-dns` | ✅ реальная утечка закрыта |
| 2 | Chrome не применял Secure DNS (ни настройка, ни флаги, ни правка профиля) | Файл политики Chrome в `/etc/opt/chrome/policies/managed/` | ✅ сработало |
| 3 | Подпись Google «Россия, г. Тверь» в футере выдачи | Google → Настройки поиска → Регион поиска = Нидерланды | ✅ сработало |

Отдельно: «Россия, Москва» в browserleaks при работающем VPN — это **ошибка GeoIP у Cloudflare anycast** (172.68.x/172.69.x), физически egress был Берлин (162.158.245.x). После включения DoH через Google она исчезла.

---

## 1. DNS в NetworkManager (главный фикс утечки)

Симптом: в `resolvectl status` у `wlo1` DNS был `192.168.0.1` (роутер), и часть запросов уходила провайдеру напрямую, мимо tun.

```bash
nmcli connection modify "Автоматически настроить DIR-842-5G-admin" \
  ipv4.dns "1.1.1.1" ipv4.ignore-auto-dns yes
nmcli device reapply wlo1
```

Проверка:

```bash
resolvectl status | grep -E "Link|DNS Servers|Current DNS"
# у wlo1 и happ-xray должно быть 1.1.1.1

# настоящий тест: DNS-сокеты должны идти внутрь туннеля
ss -unap | grep ":53 "
# ожидаем 172.19.0.1 -> 1.1.1.1:53, а не 192.168.0.1
```

Права на изменение системных соединений NM были уже разрешены (`org.freedesktop.NetworkManager.settings.modify.system = да`), поэтому sudo не понадобился.

Бэкап исходных настроек: `/tmp/opencode/nmcli-backup-20261208-202626.txt` (файл во временной папке — при перезагрузке пропадёт, при необходимости пересоздать: `nmcli connection show "<имя>"`).

Откат:

```bash
nmcli connection modify "Автоматически настроить DIR-842-5G-admin" ipv4.dns "" ipv4.ignore-auto-dns no
nmcli device reapply wlo1
```

## 2. Chrome Secure DNS — только через политику

Что **не сработало** (проверено на Chrome 158.0.8127.107):

- включение ползунка «Безопасный DNS» в настройках — настройка не переключается;
- ручная правка `~/.config/google-chrome/Local State` и `~/.config/google-chrome/Default/Preferences` (`dns_over_https = {mode: secure, templates: ...}`) — Chrome значение сохраняет, но **не применяет**: соединений DoH нет;
- флаги `--dns-over-https-mode` / `--dns-over-https-templates` — в этой сборке **отсутствуют в бинаре**, поэтому бесполезны.

Что **сработало** — файл управляемой политики (нужен root):

```bash
sudo mkdir -p /etc/opt/chrome/policies/managed
sudo tee /etc/opt/chrome/policies/managed/secure-dns.json >/dev/null <<'EOF'
{
  "DnsOverHttpsMode": "secure",
  "DnsOverHttpsTemplates": "https://dns.google/dns-query"
}
EOF
```

Затем полностью перезапустить Chrome (не просто закрыть окно):

```bash
pkill -x chrome      # важно: -x, а не -f, иначе убьёт саму команду
google-chrome --restore-last-session
```

Проверка, что DoH реально работает:

```bash
ss -tnp | grep chrome | grep "8.8.8.8:443"
# ожидаем ESTAB 172.19.0.1 -> 8.8.8.8:443
```

Результат: настройка Secure DNS в Chrome стала серой с пометкой «управляется организацией» — это нормально для политики.

Бэкапы профиля: `~/.config/google-chrome/Local State.bak-20261208-20*`, `~/.config/google-chrome/Default/Preferences.bak-doh`.

Откат:

```bash
sudo rm /etc/opt/chrome/policies/managed/secure-dns.json
```

Примечание: `/etc/opt/chrome/policies/managed/policy.json` — существовавший ранее файл, не трогали.

## 3. «Россия» в футере Google — это не DNS

Подпись внизу выдачи вида

> Россия — г. Тверь, Тверская обл. — «На основе ваших предыдущих действий»

берётся из **аккаунта Google** (история/домашний адрес), а не из IP. Ни VPN, ни DoH, ни `gl=NL` в URL на неё не влияют.

Что помогло:

1. Открыть <https://www.google.com/preferences?hl=ru>.
2. **Другие настройки → Язык и регион → Регион поиска**.
3. Выбрать **Нидерланды**, нажать **Подтвердить**.

(Список регионов виртуализированный: удобнее ввести «Нидерланды» в поле поиска внутри диалога, затем выбрать и подтвердить.)

Результат: футер стал `Нидерланды … — Определено с учетом дом. адреса`, Тверь и Россия исчезли из всех проверенных запросов.

### Что осталось (необязательно)

Город в футере теперь «Вашингтон, округ Колумбия (Хейгерстаун, Мэриленд), США — определено с учетом дом. адреса»: страна результатов уже Нидерланды, но город Google берёт из **домашнего адреса аккаунта**. Если нужно поменять и его: `myaccount.google.com` → «Личные данные» → «Домашний адрес» — изменить или удалить. Требует входа в аккаунт, автоматизировать нельзя.

## Итоговая проверка (что должно быть)

```bash
curl -4 -s https://api.ipify.org                  # IP VPN (94.156.131.145, NL)
resolvectl status | grep "Current DNS"            # 1.1.1.1 на wlo1 и happ-xray
ss -unap | grep ":53 "                            # только 172.19.0.1 -> 1.1.1.1:53
ss -tnp | grep chrome | grep "8.8.8.8:443"        # DoH-соединение есть
```

Эталонные результаты после настройки:

- browserleaks.com/dns: серверы только **Google LLC (Netherlands, Groningen)** и **Cloudflare (Germany, Berlin)**, Russia = 0;
- ipleak.net: 5 DNS-серверов, NL + Berlin, `hasRussia: false`;
- WebRTC: локальный адрес скрыт (mDNS), публичный — VPN;
- 2ip.ru: IP `94.156.131.145`, «Меппел, Нидерланды».

## Полезные детали окружения

- Имя NM-соединения Wi-Fi: `Автоматически настроить DIR-842-5G-admin` (UUID `ac0c821d-4c42-4948-9bb9-0fcb14d8b89a`).
- `happd.service` работает от root, xray — его дочерний процесс; DNS туннеля задаёт happd, на диске конфиг не лежит. Сменить DNS туннеля можно только через GUI Happ или root.
- `pkexec` не работает: аутентификационного агента polkit нет (только `polkitd`), поэтому root-действия — через терминал с `sudo`.
- Chrome перезапускать только `pkill -x chrome` (с `-f` паттерн совпадает с командной строкой самого шелла).
- Бэкап конфига Happ: `~/.config/Happ.conf.bak-20261208-190229`.
- IPv6 глобально нет — утечки по IPv6 нет.
