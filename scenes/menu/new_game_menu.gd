extends Control
signal slot_selected(slot_index:int)
const SaveSlot = preload("res://scenes/menu/save_slot.gd")

func setup() -> void:
	var slot_controls: Array[SaveSlot] = [$FirstSaveSlot, $SecondSaveSlot,$ThirdSaveSlot]
	var slot_manager = SlotManager.new()
	var total_star = AppSettings.get_total_star_count()
	for index in 3:
		var slot = slot_manager.get_slot(index)
		if slot != null:
			slot_controls[index].setup(slot_manager, index, total_star)
		else:
			slot_controls[index].setup(slot_manager, index, total_star)
		slot_controls[index].slot_selected.connect(_on_slot_selected)
		
func _on_slot_selected(slot_index: int) -> void:
	emit_signal("slot_selected", slot_index)
