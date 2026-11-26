{
  description = "Sam's NixOS configurations";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";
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
          patternmatching = pkgs.python3Packages.callPackage ./packages/patternmatching { };
          snirid = pkgs.python3Packages.callPackage ./packages/snirid { inherit patternmatching; };
          pythonPkg = pkgs.python3.withPackages (ps: [
            patternmatching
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
    };
}
