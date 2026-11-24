{
  lib,
  buildPythonPackage,
  fetchPypi,
  setuptools,
}:

buildPythonPackage rec {
  pname = "patternmatching";
  version = "4.0.0";
  pyproject = true;

  src = fetchPypi {
    inherit pname version;
    hash = "sha256-hbC0HA39WWziUZyiiqFd31uymTObVzGnFNqB7HDOVmc=";
  };

  build-system = [ setuptools ];

  doCheck = false;

  pythonImportsCheck = [ "patternmatching" ];

  meta = {
    description = "Pattern matching for Python data structures";
    license = lib.licenses.mit;
  };
}
