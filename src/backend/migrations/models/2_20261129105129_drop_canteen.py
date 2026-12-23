from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        DROP TABLE IF EXISTS `item_categories`;
        DROP TABLE IF EXISTS `categories`;
        DROP TABLE IF EXISTS `ledger_entries`;
        DROP TABLE IF EXISTS `order_items`;
        DROP TABLE IF EXISTS `items`;
        DROP TABLE IF EXISTS `orders`;"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        """


MODELS_STATE = (
    "eJztml9z4jYQwL+Khqdkps0ASbibvgEhPXoJdBKnvblOxydsYWtiSz5LhDBXvnsl2cb/CW"
    "YgBeo3s9qV5N/K0q6WHw2XmshhF08M+Y1fwI8GgS4SDyn5T6ABPS+WSgGHE0cpzoSGksAJ"
    "4z40uBBOocOQEJmIGT72OKZEqnaBJ3QpAXObAgMSwLBFACaAU8BtBMQgF+AbNr8BzJQAuZ"
    "5DFwgNzagdMJvO2YUcz6SGGBATa/ddzwj+PkM6pxYSjRLMX38LMSYmekUs+uk961OMHDPF"
    "DZuyAyXX+cJTsiHht0pRznqiG9SZuSRW9hbcpmSljQmXUgsR5EOOZPfcn0mcZOY4IfaIcD"
    "DTWCWYYsLGRFM4c6RTpHUwgVjW0PXRWNMfB5quN3IOiywSoEORQYl0tpgqU29vySn83G5d"
    "fbj6eNm5+ihU1DRXkg/LYOgYTGCo8Iy0xlK1Qw4DDcU4hirXmHrOoe3b0C9mm7TJEBZTzx"
    "KOeB4uYhe+6g4iFrfFz+vmGp5/dB/6n7oPZ9fNczkgFR9l8KmOwpa2apLIY8TIhdipwndl"
    "sBXcEN0hsm1tBLe1hm4rj9eDjM2pb+o2ZHYVzDnD3azlSBADj/fsdyfevr7egLjQKiWu2k"
    "qIGzYkFjJ1yPPcbwQyjl30Bvt0FxkPmGEfF9HDFsv/P3bHGvra8H7wqHXvf5fdu4x9dxS3"
    "rjaQLW0lXWSkZ52Mo1adgD+H2icgf4Kv49FA0aSMW74aMdbTvjbknOCMU53QuQ7NJJNIHI"
    "kyG1lwsAuFattZymwnm9pBfWSXm+xql+Wb2mVuT5tin3G96rmctjo9zp1NOHfKOXdynB24"
    "BeaUUU35bcoMGWpKFRgnTE6PcKu5URjUXBMGNXOQTeRBn7uIFJzF5ZzTVjXqzVDjF8wqLu"
    "ikTY15I8wifMFV942kTY15I8yY6VBsti8FZ2CPUgdBUnLDkrTLsJ4Iw33lTlH6+r7Bem88"
    "vkvF6b2hloH8dN8bCPqKvVDCPLihCq9gMkGHQy1MtkiccsZ1ynTIKZPhI8l9C0enLXfg5Y"
    "O7qBAvaI6JswhX4JG4PfxY1np95plbej1tWXv9ULxe8LGr2ctixfQ5cbMuBRNoPM+hb+qp"
    "lvSduy6OB5cVHLmh7e3nB+TAklAmUUEaim6OcBkso4UfSZNAaZuWEc03uW03K4EEWuqV5N"
    "hypCyvkmpcxHJ9RS723CZlOR8Z1DcBBNIUPCPkMVU7sxFw6QQ7QX3sjGHXE8/9h6eb8wsw"
    "gIYdGDCEGKDic5EW2Ad0TooqdHsapS7WHVaxjmPuVLqqWhmcYGljL8Wk5MxynDX0WrKAM2"
    "ankHmuO5gHX7TUmRwhPbvvfjlPnct349GvkXrCBf27cS9Dvo6UTy1mqiPl/6PXyyLllNdV"
    "GFUlQkhYvB0mHINzdxAp5HKPNOA83VvqI2yRz2ihIA/FjCAxiuKDzF/UjgxuWXIhxD6cr4"
    "LV5KIS7y7eGAVXdv3uY797M2gsy5O5faYpXeRjw24UJClhy9oUBcY6b6Un5UDrwP+wAv8X"
    "5FctOCVMTjD438v/muRHVYFwqH6CdPdSZxIj8sLq9G+P41FJZB+bZAM8bHDwD3AwO8bTfw"
    "1cCWN9bpVNozLhmeygVxQdvOdhtvwXQ7AHgw=="
)
