# Inventory: thiet ke

Tep can tao: `scripts/inventory.gd`. Logic thuan, `extends RefCounted`, `class_name Inventory`, khong phu thuoc scene.
Dinh dang theo gdformat (thut le bang tab) va qua gdlint.

API:
- `_init(max_slots: int = 20, max_stack: int = 99)`: gia tri nho hon 1 duoc nang len 1.
- `add_item(id: String, count: int = 1) -> int`: tra ve so luong KHONG them duoc.
  Lap day stack cung id truoc, sau do mo slot moi. id rong: khong them, tra ve count. count <= 0: tra ve 0.
- `remove_item(id: String, count: int = 1) -> bool`: thieu so luong, id rong hoac count <= 0 thi tra false
  va khong doi gi. Lay tu stack sau cung truoc; slot rong bi xoa.
- `count_of(id: String) -> int`: tong so luong cua id.
- `used_slots() -> int`
- `get_slots() -> Array`: ban sao cac slot `{"id": String, "count": int}`; sua ban sao khong anh huong inventory.
