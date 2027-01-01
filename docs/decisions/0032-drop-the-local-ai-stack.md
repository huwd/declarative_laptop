# 0032. Drop the local AI stack until it's needed again

- **Status:** Accepted
- **Decided by:** @huwd
- **Decided:** 2027-01-01
- **Recorded:** 2027-01-01
- **Discussion:** [#205](https://github.com/huwd/declarative_laptop/pull/205), [#206](https://github.com/huwd/declarative_laptop/issues/206), [#207](https://github.com/huwd/declarative_laptop/issues/207)

## Summary

The Framework ran a local AI stack: Ollama on the integrated GPU, Open WebUI as a chat interface, and opencode set up to use the local models.
Nothing used it, and it had become costly: Ollama stopped building on `nixos-unstable`, and Open WebUI was the largest and slowest part of the system closure, with its own vulnerability triage statements.
The configuration drops the whole stack, including opencode and the chosen models.
The removed module and guide stay in the history, so the stack can come back when it's wanted, and [0011](0011-vulkan-for-local-inference.md)'s measurements still apply then.

## Context

[#39](https://github.com/huwd/declarative_laptop/issues/39) set up offline models on `framework-13`, and [0011](0011-vulkan-for-local-inference.md) chose Ollama's Vulkan backend.
`modules/local-llm.nix` enabled Ollama and Open WebUI, neither started at boot.
It also raised the share of system memory the GPU can use with two `ttm` kernel parameters, and gave opencode an Ollama provider with three models.

On 2027-01-01, the stack was costly to keep for three reasons:

- **Ollama blocked the update.** `ollama-vulkan` 0.40.26 fails to build in Nixpkgs since the revision of 28 December 2026, because llama.cpp's Vulkan backend downloads `shaderc` during the build, which the sandbox blocks ([NixOS/nixpkgs#604822](https://github.com/NixOS/nixpkgs/issues/604822)). The fix, [NixOS/nixpkgs#606755](https://github.com/NixOS/nixpkgs/pull/606755), was open and unreviewed. Without a workaround, the system couldn't move to a newer Nixpkgs, including one that fixes the ffmpeg and unbound findings holding up [#205](https://github.com/huwd/declarative_laptop/pull/205).
- **Open WebUI weighed on CI and triage.** It's unfree, so cache.nixos.org never has it, and it needed its own Cachix cache ([0028](0028-share-ci-builds-of-slow-unfree-packages-through-cachix.md)). It also pulled `torch`, `pyarrow` and `nltk` into the closure, along with the triage statements that exist because of them.
- **Nothing used it.** The maintainer wasn't running local models, or opencode, which was set up for them.

## Options considered

### Drop the whole stack (chosen)

Remove the module, opencode, the guide and the model list, and keep them in the history.
This unblocks the update at once, and shrinks the closure, CI time and triage.
Coming back means restoring two files and re-checking that Ollama builds and still finds the GPU.

### Hold Ollama back on an older Nixpkgs

Take `ollama-vulkan` 0.40.22 from a second, older Nixpkgs input until #606755 lands.
This is the kind of case [#206](https://github.com/huwd/declarative_laptop/issues/206) is about, and it would keep the stack working.
It lost because it keeps paying for something unused: a second Nixpkgs to check and track, older libraries in the closure, and Open WebUI's costs unchanged.

### Drop Ollama, keep the rest

Without Ollama, Open WebUI and opencode's local provider have nothing to talk to.
This keeps the costs and removes the use.

### Stop importing the module, but keep the file

Nothing would check the file any more, so it would go stale unnoticed.
The history keeps it as well, with the guide that explains it.

## Decision

`framework-13` no longer imports a local AI module, and the repository no longer contains one.
Home Manager no longer enables opencode, and the `ai` development shell no longer mentions it.
The repository no longer has `docs/local-llm.md`.
The list of packages CI shares through Cachix is empty; the mechanism from 0028 stays for the next slow, unfree package.
This record supersedes 0011, whose findings on Vulkan and ROCm still hold for a future stack.

## Consequences

- The Nixpkgs revision of 29 December 2026 builds without a workaround for Ollama.
- The closure loses Open WebUI, Ollama and their dependencies, so CI builds faster and there are fewer findings to triage.
- The Cachix cache `declarative-laptop` has nothing to hold until another package needs it.
- Removing the stack from the configuration doesn't delete its data. The downloaded models in `/var/lib/private/ollama`, Open WebUI's data in `/var/lib/open-webui`, and opencode's own files in `~/.config/opencode` and `~/.local/share/opencode` stay until they're deleted by hand.
- To bring the stack back, restore `modules/local-llm.nix` and `docs/local-llm.md` from [8b27a5d](https://github.com/huwd/declarative_laptop/tree/8b27a5da1ba9e13cd7cc3e9ec31f5bdb4c920f14), import the module in `hosts/framework-13/configuration.nix`, re-enable opencode, and follow 0011's advice to check the logs after upgrading Ollama.
- Bringing it back needs a new record, which can also revisit 0011's choice of backend.
