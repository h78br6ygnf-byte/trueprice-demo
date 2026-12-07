from scripts.import_awin_feed import condition_for, money, product_for, storage_gb


def test_awin_money_parsing():
    assert money("1,299.99 EUR") == 1299.99
    assert money("899,90") == 899.90
    assert money("1.299,99 EUR") == 1299.99
    assert money("-20.00") is None


def test_awin_model_matching_prefers_longest_model():
    assert product_for("Apple iPhone 17 Pro Max 256GB") == (
        "apple-iphone-17-pro-max",
        "iPhone 17 Pro Max",
    )


def test_awin_storage_and_condition_are_not_guessed():
    assert storage_gb("", "Apple iPhone 17 Pro 512GB") == 512
    assert storage_gb("", "Apple iPhone 17 Pro") is None
    assert condition_for("Refurbished - Grade A") == "REFURBISHED"
    assert condition_for("") is None
    assert condition_for("new or refurbished") is None
