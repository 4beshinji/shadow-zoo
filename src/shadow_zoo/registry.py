"""Built-in catalogs; custom adapters can be registered without changing the runner."""

from .attribute import predict_attribute_bank, prepare_attribute_inputs
from .contracts import Adapter, Registry
from .datasets import (
    load_adult,
    load_adult_projection,
    load_csv,
    load_csv_v2,
    load_grouped_csv,
    load_grouped_synthetic,
    load_heart_failure,
    load_multisource_csv,
    load_synthetic,
    load_synthetic_world,
)
from .tabular import generate_bank, predict_bank, prepare_generator_inputs, prepare_mia_inputs


def default_registry() -> Registry:
    result = Registry()
    for name, function in (("adult", load_adult), ("csv", load_csv), ("synthetic", load_synthetic)):
        result.register("dataset", Adapter(name, "1", function))
    result.register("generator", Adapter(
        "tabular_controls", "2", generate_bank, prepare_inputs=prepare_generator_inputs
    ))
    result.register("attack", Adapter(
        "tabular_mia", "2", predict_bank, prepare_inputs=prepare_mia_inputs
    ))
    result.register("dataset", Adapter("csv_v2", "2", load_csv_v2))
    result.register("dataset", Adapter("multisource_csv", "1", load_multisource_csv))
    result.register("dataset", Adapter("heart_failure", "1", load_heart_failure))
    result.register("dataset", Adapter("grouped_csv", "1", load_grouped_csv))
    result.register("dataset", Adapter("grouped_synthetic", "1", load_grouped_synthetic))
    result.register("attack", Adapter(
        "tabular_aia", "2", predict_attribute_bank, prepare_inputs=prepare_attribute_inputs
    ))
    result.register("dataset", Adapter("synthetic_world", "1", load_synthetic_world))
    result.register("dataset", Adapter("adult_projection", "1", load_adult_projection))
    from .methods.api import generate_bank as generate_clinical
    from .methods.api import predict_aia_bank as predict_clinical_aia
    from .methods.api import predict_mia_bank as predict_clinical_mia
    from .methods.api import prepare_aia_inputs as prepare_clinical_aia
    from .methods.api import prepare_generator_inputs as prepare_clinical_generator
    from .methods.api import prepare_mia_inputs as prepare_clinical_mia

    result.register("generator", Adapter(
        "clinical_processing", "2", generate_clinical,
        prepare_inputs=prepare_clinical_generator,
    ))
    result.register("attack", Adapter(
        "clinical_mia", "3", predict_clinical_mia, prepare_inputs=prepare_clinical_mia
    ))
    result.register("attack", Adapter(
        "clinical_aia", "2", predict_clinical_aia, prepare_inputs=prepare_clinical_aia,
    ))
    from .methods import configured

    result.register("generator", Adapter(
        "configured_processing", "2", configured.generate_bank,
        prepare_inputs=configured.prepare_generator,
    ))
    result.register("attack", Adapter(
        "configured_mia", "2", configured.predict_mia_bank,
        prepare_inputs=configured.prepare_mia,
    ))
    result.register("attack", Adapter(
        "configured_aia", "2", configured.predict_aia_bank,
        prepare_inputs=configured.prepare_aia,
    ))
    return result
