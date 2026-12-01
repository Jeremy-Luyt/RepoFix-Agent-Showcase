from src.response_parser import extract_message_text
import pytest

def test_valid_response():
    response = {
        "choices": [
            {
                "message": {
                    "content": "Hello!"
                }
            }
        ]
    }


    result = extract_message_text(response)
    assert result == "Hello!"

def test_empty_content():
    response = {
        "choices": [
            {
                "message": {
                    "content": ""
                }
            }
        ]
    }

    result = extract_message_text(response)

    assert result == ""



def test_missing_choices():
    response = {}

    with pytest.raises(ValueError):
        result = extract_message_text(response)

@pytest.mark.parametrize(
    "bad_response",
    [
        {"choices": []},
        {"choices": "Hello"},
    ],
)
def test_invalid_choices(bad_response):
    with pytest.raises(ValueError):
        result = extract_message_text(bad_response)



def test_invalid_content_type():

    response = {
    "choices": [
        {
            "message": {
                "content": 123
            }
        }
    ]
}

    with pytest.raises(TypeError):
        result = extract_message_text(response)