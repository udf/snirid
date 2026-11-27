{
  lib,
  buildPythonPackage,
  setuptools,
}:

buildPythonPackage {
  pname = "snirid";
  version = "0.1.0";
  pyproject = true;

  src = ./.;

  build-system = [ setuptools ];

  pythonImportsCheck = [ "snirid" ];

  meta = {
    description = "Python daemon for plugins interacting with the Niri compositor via IPC";
    license = lib.licenses.mit;
  };
}
