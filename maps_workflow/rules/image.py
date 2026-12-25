import hashlib
from pathlib import Path

from pydantic import BaseModel

from maps_workflow.baserule import BaseRule
from maps_workflow.exceptions import RuleViolationError

MAPRES_DIR = Path("data/mapres")
CUSTOM_MAPRES_DIR = Path("data/custom_mapres")


def _stems(directory: Path) -> list[str] | None:
    if not directory.is_dir():
        return None
    return [f.stem for f in directory.iterdir() if f.is_file()]


class ValidParams(BaseModel):
    pass


class Valid(BaseRule):
    params: ValidParams

    def get_params_model(self):
        return ValidParams

    def evaluate(self):
        violations = []
        external_mapres = _stems(MAPRES_DIR)
        custom_mapres = _stems(CUSTOM_MAPRES_DIR)
        if (external_mapres is None or custom_mapres is None) and len(self.map_file.images) > 0:
            return [
                RuleViolationError(
                    message="The mapres lists are not available here, images could not be checked",
                    errors=[str(MAPRES_DIR), str(CUSTOM_MAPRES_DIR)],
                )
            ]
        for image in self.map_file.images:
            if image.height() % 16 != 0:
                violations.append(
                    RuleViolationError(
                        message=f"{image.name} height is not divisable by 16, may encounter visual bugs",
                        errors=[image.height(), "%", 16],
                    )
                )

            if image.width() % 16 != 0:
                violations.append(
                    RuleViolationError(
                        message=f"{image.name} width is not divisable by 16, may encounter visual bugs",
                        errors=[image.width(), "%", 16],
                    )
                )

            if image.is_embedded():
                if image.data is not None and image.data.size > 0:
                    sha512_hash = hashlib.sha512()
                    sha512_hash.update(image.data.all().tobytes())

                    # print(image.name)
                    # print(sha512_hash.hexdigest())
                    # TODO: Check hash against known hashes otherwise ask for permission
                    if f"{image.name}-{sha512_hash.hexdigest()}" not in custom_mapres:
                        violations.append(
                            RuleViolationError(
                                message=f"{image.name}-{sha512_hash.hexdigest()}.png is not an allowed custom mapres. "
                                f"Ask mappers to approve it first",
                                errors=[image.name, ">", 0],
                            )
                        )
                else:
                    violations.append(
                        RuleViolationError(
                            message=f"{image.name} is embedded but has no data.",
                            errors=[image.data.size, ">", 0],
                        )
                    )

            if image.is_external():
                if image.name not in external_mapres:
                    violations.append(
                        RuleViolationError(
                            message=f"{image.name} is not a valid mapres, "
                            f"either the mapres is missing or you have used a wrong one",
                            errors=[image.name, ">", 0],
                        )
                    )

        return violations

    def explain(self):
        return ["setting", "in", None]
