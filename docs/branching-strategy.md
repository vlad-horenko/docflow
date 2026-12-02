# Стратегія роботи з гілками: GitHub Flow

Обґрунтування вибору — у [ADR-0004](adr/0004-ci-platform-versioning-quality-gates.md).

## Правила

1. `main` — єдина довгоживуча гілка; у будь-який момент придатна до розгортання.
2. Кожна зміна виконується в короткоживучій гілці від `main`:
   `feature/<опис>`, `fix/<опис>`, `chore/<опис>`, `docs/<опис>`. Гілка живе не довше 1–2 днів.
3. Зміни потрапляють у `main` лише через Pull Request. Прямий push заборонено правилами захисту гілки.
4. Pull Request можна злити, коли:
   - усі перевірки CI зелені (Lint, Test backend, Test frontend, Integration, Security scan, Build);
   - є щонайменше одне схвалення (Approve);
   - гілка актуальна щодо `main`, усі обговорення закрито.
5. Злиття — «Squash and merge»: один коміт у `main` на один Pull Request, лінійна історія.
6. Кожен коміт у `main` автоматично збирається в образи з тегом `VERSION-SHA7` і розгортається (workflow CD).
7. Реліз: змінити файл `VERSION` (SemVer) у Pull Request, після злиття поставити тег `vX.Y.Z` —
   конвеєр додасть образам теги `X.Y.Z` та `X.Y`.

## Типовий цикл

```bash
git switch -c feature/document-search main
# ... зміни, локальна перевірка
make lint test
git commit -am "Пошук документів за назвою"
git push -u origin feature/document-search
gh pr create --fill          # CI запускається автоматично
# після схвалення та зелених перевірок
gh pr merge --squash --delete-branch
```

## Формат повідомлень комітів

Короткий заголовок у наказовому способі (до 72 символів), за потреби — тіло з поясненням «чому».
Посилання на задачу: `Refs #12` / `Closes #12`.
