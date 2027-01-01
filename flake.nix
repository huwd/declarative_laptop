{
  description = "Huw's NixOS configuration";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

    nixos-hardware.url = "github:NixOS/nixos-hardware/master";

    home-manager = {
      url = "github:nix-community/home-manager";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    nur = {
      url = "github:nix-community/NUR";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    # NixOS module and package for the immurok fingerprint key
    immurok = {
      url = "github:huwd/immurok-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    {
      self,
      nixpkgs,
      nixos-hardware,
      home-manager,
      nur,
      immurok,
      ...
    }:
    let
      system = "x86_64-linux";
      pkgs = nixpkgs.legacyPackages.${system};
    in
    {
      nixosConfigurations.framework-13 = nixpkgs.lib.nixosSystem {
        inherit system;
        modules = [
          # Framework Laptop 13 Pro, AMD Ryzen AI 300 Series (Strix Point)
          nixos-hardware.nixosModules.framework-amd-ai-300-series

          # Declares services.immurok; ./modules/immurok.nix turns it on
          immurok.nixosModules.default

          ./hosts/framework-13/configuration.nix

          # NUR overlay — provides pkgs.nur.repos.rycee.firefox-addons
          { nixpkgs.overlays = [ nur.overlays.default ]; }

          home-manager.nixosModules.home-manager
          {
            home-manager = {
              useGlobalPkgs = true;
              useUserPackages = true;
              users.huw = import ./home/huw;
            };
          }
        ];
      };

      nixosConfigurations.dell-xps-13-9343 = nixpkgs.lib.nixosSystem {
        inherit system;
        modules = [
          nixos-hardware.nixosModules.dell-xps-13-9343

          ./hosts/dell-xps-13-9343/configuration.nix

          { nixpkgs.overlays = [ nur.overlays.default ]; }

          home-manager.nixosModules.home-manager
          {
            home-manager = {
              useGlobalPkgs = true;
              useUserPackages = true;
              users.huw = import ./home/huw;
            };
          }
        ];
      };

      # nix develop .#ai  — or add `use flake .#ai` to an .envrc
      devShells.${system}.ai = import ./modules/development/ai-shell.nix { inherit pkgs; };

      packages.${system} = {
        # nix run .#vale -- <files>  — prose linter with this repo's styles (just docs-prose)
        vale = import ./packages/vale.nix { inherit pkgs; };

        # nix build .#docs-site  — the documentation site (just docs-site, just docs-serve)
        docs-site = import ./packages/docs-site.nix { inherit pkgs; };

        # nix build .#secrets-tools  — with-secrets, secrets-edit and sops-age-derive
        secrets-tools = import ./packages/secrets-tools.nix { inherit pkgs; };

        # nix build .#git-sign-off  — sign off and sign an agent's commits, then push
        git-sign-off = import ./packages/git-sign-off.nix { inherit pkgs; };

        # nix build .#cook-mcp  — the Cooklang MCP server, built from a reviewed tag
        cook-mcp = import ./packages/cook-mcp.nix { inherit pkgs; };

        # nix run .#vulnix -- <args>  — vulnix that falls back to cached NVD data (ADR 0033)
        vulnix = import ./packages/vulnix.nix { inherit pkgs; };

        # nix build .#vuln-triage  — validate the vulnerability triage and compile it for each scanner
        vuln-triage = import ./packages/vuln-triage.nix {
          inherit pkgs;
          inherit (self) lastModified;
        };
      };
    };
}
