{
  lib,
  buildPythonPackage,
  setuptools,
  patternmatching,
}:

buildPythonPackage {
  pname = "snirid";
  version = "0.1.0";
  pyproject = true;

  src = ./.;

  build-system = [ setuptools ];
  propagatedBuildInputs = [ patternmatching ];

  pythonImportsCheck = [ "snirid" ];

  meta = {
    description = "Python daemon for plugins interacting with the Niri compositor via IPC";
    license = lib.licenses.mit;
  };
}
