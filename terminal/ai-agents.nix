{ pkgs, ... }:
{
  # AI coding agents. Updates arrive with the weekly flake update — the
  # nixpkgs claude-code wrapper sets DISABLE_AUTOUPDATER, as the store is
  # read-only.
  # No `settings` here on purpose: each tool writes its own config files
  # (~/.claude/settings.json etc.), and a Home Manager-managed copy would be
  # read-only in the Nix store.
  programs = {
    claude-code.enable = true;
    opencode.enable = true;
    codex.enable = true;
  };

  # MCP servers the agents use. Each one's registration and permissions live
  # with the project that uses it, not here (see the comment above).
  home.packages = [
    # Cooklang recipes, registered by ~/Projects/cooklang (huwd/composer#131)
    (import ../packages/cook-mcp.nix { inherit pkgs; })
  ];
}
