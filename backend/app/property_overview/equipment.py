"""チェック欄で選ぶ、設備の一覧。

足すときは、ここと、画面の frontend/src/property-overview/equipment.ts に 1 行ずつ書く。
DB に入っている物件が読めなくなるので、名前を変えたり消したりするときは、入っている値も直す。
"""

from typing import Literal

Equipment = Literal[
    # バス・トイレ
    "separate_bath",
    "bath_reheating",
    "bathroom_dryer",
    "washlet",
    "separate_washbasin",
    "indoor_laundry",
    # キッチン
    "system_kitchen",
    "counter_kitchen",
    "gas_stove",
    "induction_stove",
    "two_burners",
    "dishwasher",
    "water_purifier",
    # セキュリティ
    "auto_lock",
    "video_intercom",
    "security_camera",
    "pick_resistant_key",
    "electronic_lock",
    "caretaker",
    # 収納
    "walk_in_closet",
    "closet",
    "oshiire",
    "shoe_closet",
    "storage_room",
    "underfloor_storage",
    # 冷暖房
    "air_conditioner",
    "floor_heating",
    "gas_heating",
    "ventilation",
    "double_glazing",
    # 通信
    "internet_ready",
    "free_internet",
    "wifi",
    "cable_tv",
    "bs_antenna",
    "cs_antenna",
    # 共用施設
    "elevator",
    "delivery_box",
    "bicycle_parking",
    "motorcycle_parking",
    "garbage_anytime",
    "lounge",
]
