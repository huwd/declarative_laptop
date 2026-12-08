# cook-mcp: the Model Context Protocol server for Cooklang recipes, built
# from source. `nix build .#cook-mcp` builds it and runs its tests.
#
# Built from the reviewed tag rather than from npm: @cookmd/mcp downloads a
# prebuilt binary in its postinstall, so building from source runs the code
# that was reviewed (~/Projects/cooklang/docs/cook-mcp-review.md,
# huwd/composer#131).
#
# The MCP registration, its permissions and COOK_RECIPES_DIR live in the
# cooklang repository, not here; NUTRITION_API_TOKEN must never be set.
{ pkgs }:
pkgs.rustPlatform.buildRustPackage {
  pname = "cook-mcp";
  version = "0.2.3";

  # Pinned to the commit behind tag v0.2.3, not the tag, so a moved tag
  # can't change what's built. Before moving this pin to a new version,
  # review its diff against the last reviewed tag (v0.2.3).
  src = pkgs.fetchFromGitHub {
    owner = "cook-md";
    repo = "cook-mcp";
    rev = "ba708fd4612e4489333c1b4a946b7acfd5958ef3";
    hash = "sha256-nNPx5u1sgrwe3C/6crTGSRUGi9LnnlFY+NfCwXaY47k=";
  };

  # The crates in its Cargo.lock, vendored. Update with the pin: set it to
  # pkgs.lib.fakeHash and copy the hash the failed build reports.
  cargoHash = "sha256-pnh2P0VmvZc45xjVuQz5mJLy/SL/0PRFmkqCy903zFg=";

  # Skipped: this test sends roots/list_changed and calls a tool straight
  # after, but the server handles messages concurrently, so on a busy
  # builder the call can overtake the notification (it failed in CI on
  # PR #190). It covers choosing the recipe folder from the client's MCP
  # roots, which COOK_RECIPES_DIR switches off in our setup. Check whether
  # it's still needed when moving the pin.
  checkFlags = [
    "--skip=client_roots_choose_the_recipe_folder_when_started_in_root_dir"
  ];

  meta = {
    description = "MCP server for Cooklang recipes and cook.md";
    homepage = "https://github.com/cook-md/cook-mcp";
    license = pkgs.lib.licenses.mit;
    mainProgram = "cook-mcp";
  };
}
