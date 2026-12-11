# Hackathon-project-NetOps
this is an idea for our hackathon grp

## Dashboard look and rollback

The dashboard has two looks. The new glass look is the default. The old look is kept as a backup:

- Live: turn on **Classic look (backup)** at the bottom of the sidebar.
- By default: start with `NETOPS_THEME=classic make demo` (or set it in `.env`).
- Full rollback: the branch `backup/pre-redesign` holds the dashboard exactly as it was before the redesign
  (`git checkout backup/pre-redesign`), or revert the redesign pull request.

Motion is switched off for anyone whose system asks for reduced motion.
