{
  config,
  lib,
  pkgs,
  ...
}:

let
  cfg = config.services.snirid;
  sniridPackage = pkgs.python3.pkgs.callPackage ../packages/snirid { };

  extraPythonPackages =
    ps:
    if builtins.isFunction cfg.extraPythonPackages then
      cfg.extraPythonPackages ps
    else
      cfg.extraPythonPackages;

  python = cfg.pythonPackage.withPackages (ps: [ cfg.package ] ++ extraPythonPackages ps);

  args = [
    "-m"
    "snirid"
  ]
  ++ (lib.optionals (cfg.pluginDirs != [ ]) ([ "--plugin-dirs" ] ++ map toString cfg.pluginDirs))
  ++ cfg.extraArgs;
in
{
  options.services.snirid = {
    enable = lib.mkEnableOption "Sam's Niri Daemon: a plugin-based Niri IPC daemon written in Python";

    package = lib.mkOption {
      type = lib.types.package;
      default = sniridPackage;
      description = "The snirid Python package to run.";
    };

    pluginDirs = lib.mkOption {
      type = lib.types.listOf lib.types.path;
      default = [ ];
      example = [ ./plugins ];
      description = "Directories containing snirid plugins.";
    };

    extraArgs = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
      example = [
        "--log-level"
        "DEBUG"
      ];
      description = "Additional arguments passed to `python -m snirid`.";
    };

    extraPythonPackages = lib.mkOption {
      type = lib.types.either (lib.types.functionTo (lib.types.listOf lib.types.package)) (
        lib.types.listOf lib.types.package
      );
      default = [ ];
      example = lib.literalExpression "ps: [ ps.requests ]";
      description = ''
        Extra Python packages available to snirid. This may be a list of packages
        or a function receiving the configured Python package set.
      '';
    };

    pythonPackage = lib.mkOption {
      type = lib.types.package;
      default = pkgs.python3;
      description = "Base Python package to use.";
    };
  };

  config = lib.mkIf cfg.enable {
    systemd.user.services.snirid = {
      Unit = {
        Description = "Niri plugin daemon";
        After = [
          "niri.service"
          config.wayland.systemd.target
        ];
        PartOf = [ config.wayland.systemd.target ];
        Requisite = [ config.wayland.systemd.target ];
        ConditionEnvironment = [
          "WAYLAND_DISPLAY"
          "NIRI_SOCKET"
        ];
      };

      Install = {
        WantedBy = [ config.wayland.systemd.target ];
      };

      Service = {
        Environment = [ "PYTHONUNBUFFERED=1" ];
        Type = "simple";
        Restart = "always";
        RestartSec = 5;
        ExecStart = lib.escapeShellArgs ([ (lib.getExe python) ] ++ args);
      };
    };
  };
}
