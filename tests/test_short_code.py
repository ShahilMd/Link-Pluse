from _pytest import monkeypatch
from app.routes import generate_short_code
import pytest


def test_default_short_code():
    result = generate_short_code()

    assert len(result) == 7

# parametrize help to test the same fuction with different argument value 

@pytest.mark.parametrize("length",[1,3,5,8,14,20])
def test_custom_short_code_length(length):
    result = generate_short_code(length)

    assert len(result) == length



def test_short_code_contains_only_alphanumeric():
    result = generate_short_code()

    assert result.isalnum()

def test_invalid_length_type():
    with pytest.raises(TypeError):
        generate_short_code("abc")


def test_zero_length_short_code():
    with pytest.raises(ValueError):
        generate_short_code(0)

@pytest.mark.parametrize("length", [-1,-20,-100])
def test_negative_short_code_length(length):
    with pytest.raises(ValueError):
        generate_short_code(length)


def test_short_code_with_mocked_randomness(monkeypatch):
    call_count = 0

    def fake_choice(characters):
        nonlocal call_count
        call_count += 1
        return "A"

    monkeypatch.setattr(
        "app.routes.secrets.choice",
        fake_choice
    )

    result = generate_short_code(5)

    assert result == "AAAAA"
    assert call_count == 5