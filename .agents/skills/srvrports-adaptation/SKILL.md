---
name: srvrports-adaptation
description: Add, update, or diagnose an upstream library or command port in SrvrPorts, including provenance, SDK compatibility, and focused SrvrOS guest validation.
---

Start with [the port development guide](../../../docs/development.md) and the
affected `srvros/<name>/PORT.md`. Inspect the nested source pins and the port
recipe before changing the checkout. Use a matched SrvrOS tree for builds,
the SDK, and disposable guest disks.

Trace a compatibility failure to the port adaptation or the OS contract.
Change the generic OS API in SrvrOS when the fix belongs there. Preserve
upstream source provenance and keep adaptations reviewable outside the
upstream tree or in a generated build copy.

Run the affected port's documented host and guest checks. Record the usable
guest commands and remaining restrictions in its manifest. Publish the port
commit before proposing the OS pin, and give the exact tested revisions.
