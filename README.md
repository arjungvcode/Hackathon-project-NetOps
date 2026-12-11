# Hackathon-project-NetOps
this is an idea for our hackathon grp

## Dashboard look and rollback

The dashboard has three looks. **Apple** (dark macOS style) is the default. The two earlier looks are kept as backups:

- **Glass**: the mauve glass redesign.
- **Classic**: the dashboard as it was before any redesign.

How to switch:

- Live: pick one from the **Look** menu at the bottom of the sidebar.
- By default: start with `NETOPS_THEME=glass make demo` or `NETOPS_THEME=classic make demo` (or set it in `.env`).
- Full rollback: the branch `backup/pre-redesign` holds the dashboard exactly as it was before the redesign
  (`git checkout backup/pre-redesign`), or revert the redesign pull requests.

Motion is switched off for anyone whose system asks for reduced motion.
