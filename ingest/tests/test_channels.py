import pytest

from lguitou_ingest.channels import InvalidChannel, parse_channel_ref


@pytest.mark.parametrize(
    "value",
    [
        "Synthetic_Shop",
        "@synthetic_shop",
        "t.me/synthetic_shop",
        "https://t.me/synthetic_shop/",
        "https://t.me/s/synthetic_shop",
        "https://t.me/synthetic_shop/123",
        "  synthetic_shop  ",
    ],
)
def test_public_references(value):
    assert parse_channel_ref(value) == "synthetic_shop"


@pytest.mark.parametrize(
    "value",
    [
        "https://t.me/+AbCdEf123456",
        "t.me/joinchat/AbCdEf123456",
        "https://t.me/c/123456/7",
        "+AbCdEf123456",
        "joinchat",
        "addstickers",
        "http://t.me/synthetic_shop",
        "https://evil.test/t.me/synthetic_shop",
        "https://t.me.evil.test/synthetic_shop",
        "abc",
        "1synthetic",
        "synthetic-shop",
        "../../etc/passwd",
        "synthetic_shop?before=1",
        "synthetic_shop\nother",
        "synthetic_shoK",
        "a" * 33,
        "",
    ],
)
def test_private_or_malformed_references_are_refused(value):
    with pytest.raises(InvalidChannel):
        parse_channel_ref(value)
