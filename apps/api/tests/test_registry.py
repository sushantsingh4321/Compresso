import tiktoken

from app.modules.tokenization.registry import MODELS, TOKENIZERS, Provider


def test_openai_models_use_tiktokens_own_mapping() -> None:
    for m in MODELS.values():
        if m.provider is Provider.OPENAI:
            assert TOKENIZERS[m.tokenizer_id].encoding == tiktoken.encoding_name_for_model(m.id), (
                m.id
            )


def test_gemini_models_match_google_sdk_mapping() -> None:
    from google.genai import _local_tokenizer_loader as loader

    sdk = {
        **loader._GEMINI_MODELS_TO_TOKENIZER_NAMES,
        **loader._GEMINI_STABLE_MODELS_TO_TOKENIZER_NAMES,
        **loader._GEMINI_MODELS_TO_HUGGINGFACE_TOKENIZER_NAMES,
    }
    for m in MODELS.values():
        if m.provider is Provider.GOOGLE:
            assert m.id in sdk, f"{m.id} is not in google-genai's local tokenizer table"
            assert m.tokenizer_id == f"google/{sdk[m.id]}", m.id


def test_every_model_has_a_known_tokenizer() -> None:
    assert all(m.tokenizer_id in TOKENIZERS for m in MODELS.values())
