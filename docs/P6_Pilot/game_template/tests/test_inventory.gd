extends SceneTree

const INVENTORY_PATH := "res://scripts/inventory.gd"

var _failed := 0


func _init() -> void:
	var script = load(INVENTORY_PATH)
	if script == null or not script.can_instantiate():
		printerr("FAIL: cannot load " + INVENTORY_PATH)
		quit(1)
		return
	var inv = script.new(2, 5)
	_check(inv.add_item("apple", 3) == 0, "add fits")
	_check(inv.add_item("apple", 4) == 0, "add stacks then opens a slot")
	_check(inv.used_slots() == 2, "two slots used")
	_check(inv.count_of("apple") == 7, "count after add")
	_check(inv.add_item("apple", 10) == 7, "overflow is returned")
	_check(inv.add_item("sword", 1) == 1, "no free slot")
	_check(not inv.remove_item("apple", 11), "remove too many")
	_check(inv.count_of("apple") == 10, "failed remove changes nothing")
	_check(inv.remove_item("apple", 6), "remove across stacks")
	_check(inv.used_slots() == 1, "empty slot dropped")
	_check(inv.count_of("apple") == 4, "count after remove")
	_check(inv.add_item("", 2) == 2, "empty id rejected")
	_check(inv.add_item("apple", 0) == 0, "zero add")
	_check(not inv.remove_item("apple", 0), "zero remove")
	var slots = inv.get_slots()
	slots[0]["count"] = 99
	_check(inv.count_of("apple") == 4, "get_slots returns a copy")
	var tiny = script.new(0, 0)
	_check(tiny.add_item("a", 2) == 1, "limits raised to 1")
	quit(1 if _failed > 0 else 0)


func _check(ok: bool, label: String) -> void:
	if not ok:
		_failed += 1
		printerr("FAIL: " + label)
