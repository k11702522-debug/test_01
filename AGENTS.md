# Рабочее пространство: общий репозиторий

Центральный репозиторий: https://github.com/k11702522-debug/test_01.git
GitHub CLI авторизован как k11702522-debug (HTTPS + credential helper gh), права repo/workflow/read:org.

Каждый проект публикуется в свою ветку этого репозитория:

- ~/Hermes_Workspace                 -> ветка `workspace` (корень пространства: правила, ТЗ, общие документы)
- ~/Hermes_Workspace/AI_Woodworking_Studio -> ветка `ai_woodworking`
- ~/Hermes_Workspace/codex_test      -> ветка `codex_test`
- ~/Hermes_Workspace/voice-typing    -> ветка `feature/dictation-prototype` (ветка `main` — отдельно)

Репозиторий корня (~/Hermes_Workspace/.git) виден из любого подкаталога: `git status` внутри
любой папки пространства работает. Из произвольного каталога вне пространства используйте
`git -C ~/Hermes_Workspace ...`. Ветка `workspace` не отслеживает вложенные репозитории
(codex_test, voice-typing, AI_Woodworking_Studio) — они пушатся каждый в свою ветку.

Правила для агентов (Codex, Claude Code, Hermes и другие):

- Перед работой: `git pull --ff-only` (или `git fetch`), чтобы видеть свежие изменения.
- После завершённой задачи: `git add -A && git commit -m "<короткое понятное сообщение>" && git push`.
- Пушить только в ветку своего проекта. Не пушить в чужие ветки и не трогать их.
- Никогда не делать force-push, не переписывать `main` и не удалять ветки без разрешения человека.
- Если push отклонён (истории разошлись) — остановиться и сообщить человеку, не форсить.
- Секреты, токены и пароли в репозиторий не коммитить.
- Отчёт о работе: что изменено, чем проверено, что осталось.
- Отчёты команды: `team report "<текст>"` пишет в ~/.hermes/team/reports (доступно на запись
  пользователю konstantin; агент в песочнице должен иметь этот путь в разрешённых на запись).

Codex: в ~/.codex/config.toml включён профиль разрешений `workspace-team` (default_permissions):
запись в ~/Hermes_Workspace (включая .git — коммиты), ~/.hermes/team, ~/bin, ~/.local/bin;
сеть открыта, поэтому `git fetch/push` работают из песочницы. Запись вне этих путей запрещена,
такие операции агент должен согласовывать с человеком.
