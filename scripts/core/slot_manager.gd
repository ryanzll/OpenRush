class_name SlotManager

func get_slots() -> Array[AppSettings.Slot]:
	return AppSettings.get_slots()

func get_slot(slot_index: int) -> AppSettings.Slot:
	var slots = AppSettings.get_slots()
	if slots.size() < slot_index + 1:
		return null
	return slots[slot_index]

func add_default_slot(slot_index: int) -> bool:
	var slots = AppSettings.get_slots()
	for slot in slots:
		if slot.index == slot_index:
			return false
	var new_slot = AppSettings.Slot.new()
	new_slot.index = slot_index
	slots.append(new_slot)
	AppSettings.save_local()
	return true

func clear_slot(slot_index: int) -> bool:
	if slot_index < 0 or slot_index > 2:
		return false
	var slots = AppSettings.get_slots()
	for index in slots.size():
		print(slots[index].index)
		if slots[index].index == slot_index:
			slots.remove_at(index)
			AppSettings.save_local()
			return true
	return false
