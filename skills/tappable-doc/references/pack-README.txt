Tappable document pack

With Claude Code: copy the two folders inside 'skills' into %USERPROFILE%\.claude\skills\
(so you end up with .claude\skills\tappable-doc and .claude\skills\_shared), restart Claude Code,
then ask it for 'a Tappable doc' or type /tappable-doc.

Without Claude: pip install markdown, write the content as Markdown using the front matter
shown in skills\tappable-doc\SKILL.md, then run
  python skills\tappable-doc\scripts\build_doc.py draft.md --out "Clubmatch <Subject>"
It needs Edge or Chrome installed. It writes <Subject>-v1.pdf and will not build if the
text has an em-dash in it.

The writing rules are in skills\_shared\Writing-Standard.md. Read them, the PDF is going to a client.
