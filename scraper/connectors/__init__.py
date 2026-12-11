from .files import FileConnector
from .ocds import OCDSConnector
from .sam_gov import SamGovConnector
from .socrata import SocrataConnector

REGISTRY = {
    "socrata": SocrataConnector,
    "ocds": OCDSConnector,
    "sam_gov": SamGovConnector,
    "files": FileConnector,
}
