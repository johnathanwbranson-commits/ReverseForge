# Community introduction (draft)

Title: ReverseForge — a Windows desktop frontend for REA with coding-agent handoffs

I've been building ReverseForge, an MIT-licensed Windows desktop application around REA and supporting tools. The goal is to make authorized software investigation easier to turn into a practical technical brief for a coding agent.

It coordinates selected REA inspections, optional Ghidra function/call relationships and string references, Windows menu/dialog resources and related binaries. One-Click Analysis generates an editable handoff with observed evidence, coverage gaps and next steps. The new v0.9 release adds parallel independent inspections and verified cache reuse.

This is an orchestration layer, not a replacement for REA or a full MCP frontend. All credit for the underlying analysis goes to the upstream projects. It doesn't claim to recover complete source code or automatically build an equivalent program.

Repository: https://github.com/johnathanwbranson-commits/ReverseForge
Example: https://github.com/johnathanwbranson-commits/ReverseForge/tree/main/examples
Release: https://github.com/johnathanwbranson-commits/ReverseForge/releases/latest

I'd welcome feedback from REA users on which workflows and evidence would make the handoffs more useful.
