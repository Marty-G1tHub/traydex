# Git hooks

Enable the pre-commit privacy gate once per clone:

```sh
git config core.hooksPath .githooks
```

It blocks staged secrets, real-looking emails, sensitive files
(`.env*` except `.env.example`, key files), and commits whose
`git user.email` is not a GitHub noreply address.
