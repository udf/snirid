{
  description = "Sam's Niri Daemon";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixpkgs-unstable";
  };

  outputs =
    inputs:
    let
      inherit (inputs.nixpkgs) lib;
      nixpkgs = inputs.nixpkgs;
      forSystems =
        systems: function: lib.genAttrs systems (system: function nixpkgs.legacyPackages.${system});
    in
    {
      devShells = forSystems [ "x86_64-linux" ] (
        pkgs:
        let
          snirid = (pkgs.python3Packages.callPackage ./packages/snirid { }).overridePythonAttrs (_: {
            doCheck = false;
            nativeCheckInputs = [ ];
          });
          pythonPkg = pkgs.python3.withPackages (ps: [
            snirid
            ps.pytest
          ]);
        in
        {
          default = pkgs.mkShell {
            shellHook = ''
              export NIX_PYTHON_PATH="${lib.getExe pythonPkg}"
            '';

            packages = [ pythonPkg ];
          };
        }
      );

      homeModules = {
        default = import ./modules/home-manager.nix;
        snirid = import ./modules/home-manager.nix;
      };

      lib = {
        snirid = ./packages/snirid;
      };
    };
}
