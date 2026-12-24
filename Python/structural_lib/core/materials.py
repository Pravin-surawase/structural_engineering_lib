"""Code-agnostic material models.

Provides universal material property definitions that work across all codes.
Code-specific adjustments (safety factors, stress-strain models) are handled
by the code implementations.
"""

from __future__ import annotations

from dataclasses import dataclass

from .constants import GAMMA_S, MODULUS_ELASTICITY_STEEL
from .validation import require_positive_real


@dataclass
class Concrete:
    """Concrete material properties.

    Attributes:
        fck: Positive finite characteristic compressive strength (N/mm²).
        Ec: Elastic modulus (N/mm²), auto-calculated if not provided
        density: Unit weight (kN/m³), default 25
        aggregate_size: Maximum aggregate size (mm), default 20
    """

    fck: float
    Ec: float | None = None
    density: float = 25.0
    aggregate_size: float = 20.0

    def __post_init__(self) -> None:
        require_positive_real(self.fck, "fck")
        if self.Ec is None:
            # IS 456 formula, can be overridden by code-specific factory
            self.Ec = 5000 * (self.fck**0.5)
        else:
            require_positive_real(self.Ec, "Ec")

    @property
    def fcm(self) -> float:
        """Mean compressive strength (approx fck + 8 for normal concrete)."""
        return self.fck + 8.0

    @property
    def fctm(self) -> float:
        """Mean tensile strength (approx 0.7 * sqrt(fck))."""
        return float(0.7 * (self.fck**0.5))


@dataclass
class Steel:
    """Reinforcement steel properties.

    Attributes:
        fy: Characteristic yield strength (N/mm²)
        Es: Elastic modulus (N/mm²), default 200000
        steel_type: Type of steel ("Fe415", "Fe500", "Fe550", etc.)
    """

    fy: float
    Es: float = float(MODULUS_ELASTICITY_STEEL)
    steel_type: str = ""

    def __post_init__(self) -> None:
        strength = require_positive_real(self.fy, "fy")
        require_positive_real(self.Es, "Es")
        if not self.steel_type:
            self.steel_type = (
                f"Fe{strength:g}"
                if strength in (250, 415, 500, 550)
                else f"fy{strength}"
            )

    @property
    def design_stress(self) -> float:
        """Design stress (fy/1.15 for IS 456, override for other codes)."""
        return self.fy / GAMMA_S

    @property
    def strain_at_yield(self) -> float:
        """Elastic strain at characteristic yield or proof stress (fy/Es).

        This excludes any proof offset. A design curve's plateau and the
        required tensile strain at failure belong to the section model.
        """
        return self.fy / self.Es


class MaterialFactory:
    """Factory for creating material objects with code-specific defaults.

    Usage:
        factory = MaterialFactory("IS456")
        concrete = factory.concrete(fck=30)
        steel = factory.steel(fy=500)
    """

    # Standard concrete grades by code
    CONCRETE_GRADES: dict[str, list[float]] = {
        "IS456": [20, 25, 30, 35, 40, 45, 50],
        "ACI318": [21, 28, 35, 42, 56],  # MPa equivalents
        "EC2": [20, 25, 30, 35, 40, 45, 50],
    }

    # Standard steel grades by code
    STEEL_GRADES: dict[str, dict[str, float]] = {
        "IS456": {"Fe415": 415, "Fe500": 500, "Fe550": 550},
        "ACI318": {"Grade60": 420, "Grade80": 550},
        "EC2": {"B500A": 500, "B500B": 500, "B500C": 500},
    }

    def __init__(self, code_id: str = "IS456"):
        """Initialize factory for specific code.

        Args:
            code_id: Design code identifier ("IS456", "ACI318", "EC2")
        """
        if code_id not in self.STEEL_GRADES:
            raise ValueError(f"Unsupported material code {code_id!r}.")
        self.code_id = code_id

    def concrete(
        self,
        fck: float,
        aggregate_size: float = 20.0,
        density: float = 25.0,
    ) -> Concrete:
        """Create concrete with code-specific modulus calculation."""
        require_positive_real(fck, "fck")
        # Calculate Ec based on code
        if self.code_id == "IS456":
            ec_modulus = 5000 * (fck**0.5)
        elif self.code_id == "ACI318":
            ec_modulus = 4700 * (fck**0.5)  # ACI formula
        else:  # EC2
            fcm = fck + 8
            ec_modulus = 22000 * ((fcm / 10) ** 0.3)  # Eurocode formula

        return Concrete(
            fck=fck,
            Ec=ec_modulus,
            aggregate_size=aggregate_size,
            density=density,
        )

    def steel(
        self,
        fy: float | None = None,
        grade: str | None = None,
        es_modulus: float = float(MODULUS_ELASTICITY_STEEL),
    ) -> Steel:
        """Create steel from fy or grade name.

        Args:
            fy: Positive finite yield strength (N/mm²), overrides grade.
            grade: Steel grade name (e.g., "Fe500"). Used for lookup if fy is omitted.
            es_modulus: Elastic modulus (N/mm²).

        Raises:
            ValueError: If fy is invalid or a grade-only request is unsupported.
        """
        grades = self.STEEL_GRADES[self.code_id]
        if fy is not None:
            # An explicit strength takes precedence over conflicting grade names.
            steel_grade = grade if grade and grades.get(grade, fy) == fy else ""
        elif grade is not None:
            if grade not in grades:
                raise ValueError(
                    f"Unsupported steel grade {grade!r} for {self.code_id}."
                )
            fy, steel_grade = grades[grade], grade
        elif self.code_id == "ACI318":
            fy, steel_grade = 420.0, "Grade60"
        elif self.code_id == "EC2":
            fy, steel_grade = 500.0, "B500B"
        else:
            fy, steel_grade = 500.0, "Fe500"

        return Steel(fy=fy, Es=es_modulus, steel_type=steel_grade)
