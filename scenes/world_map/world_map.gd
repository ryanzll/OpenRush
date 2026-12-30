extends Node2D

const MapFlagBulletScene := preload("res://scenes/world_map/map_flag_bullet.tscn")
const MapFlag := preload("res://scenes/world_map/map_flag.gd")

var _slot_index: int = 0

func _ready() -> void:
	var path_dict:Dictionary = {}
	for path in $Pathes.get_children():
		var path_name:String = path.name
		var splited_names = path_name.split("_")
		if splited_names.size() != 2:
			continue
		var path_index := int(splited_names[1])
		path_dict[path_index]=path
	var flag_dict: Dictionary = {}
	for flag in $Flags.get_children():
		var flag_name:String = flag.name
		var splited_names = flag_name.split("_")
		if splited_names.size() != 2:
			continue
		var flag_index := int(splited_names[1])
		flag_dict[flag_index] = flag
	
	var slot_manager = SlotManager.new()
	var slots = slot_manager.get_slots()
	var slot = slots[_slot_index]
	for stage_index in slot.stages.size():
		var stage = slot.stages[stage_index]
		var flag = flag_dict[stage_index] as MapFlag
		flag.visible = true
		flag.refresh(true, stage.star)
		if path_dict.has(stage_index) == false:
			continue
		var path:Line2D = path_dict[stage_index]
		path.visible = true
		var occluder:ReferenceRect = null
		if path.get_child_count() != 0:
			occluder = path.get_child(0) as ReferenceRect
			occluder.visible = true
		_build_path(path, occluder)
	
	var first_unplayed_slot_index = slot.stages.size()
	var unplayed_flag = flag_dict[first_unplayed_slot_index] as MapFlag
	unplayed_flag.visible = true
	
func _build_path(line: Line2D, occluder: ReferenceRect) -> void:
	var local_points = _get_evenly_spaced_points(line)
	#var global_points := PackedVector2Array()
	var rect: Rect2
	if occluder != null:
		rect = Rect2(occluder.global_position, occluder.size)
	for index in local_points.size():
		if index == 0 or index == local_points.size() - 1:
			continue
		var local_point = local_points[index]
		var global_point = line.to_global(local_point)
		if occluder != null and _point_in_rect(global_point, rect):
			continue
		var flag_bullet = MapFlagBulletScene.instantiate() as Node2D
		flag_bullet.position = global_point
		$Pathes/Path_1.add_child(flag_bullet)

func _get_line2d_total_length(line: Line2D) -> float:
	var points := line.points
	var total := 0.0
	for i in range(points.size() - 1):
		total += points[i].distance_to(points[i + 1])
	return total

## Generates evenly spaced sample points along a Line2D with spacing as close as possible to target_spacing (in local space)
func _get_evenly_spaced_points(line: Line2D, target_spacing: float = 26.0) -> PackedVector2Array:
	var pts := line.points
	var result := PackedVector2Array()
	if pts.size() < 2:
		return pts.duplicate()

	# 1. Compute each segment's length and the total length
	var total_length := 0.0
	var seg_lengths := PackedFloat32Array()
	seg_lengths.resize(pts.size() - 1)
	for i in range(pts.size() - 1):
		var d := pts[i].distance_to(pts[i + 1])
		seg_lengths[i] = d
		total_length += d

	if total_length <= 0.0 or target_spacing <= 0.0:
		result.append(pts[0])
		return result

	# 2. Find the segment count closest to target_spacing (at least 1 segment)
	var segment_count: int = maxi(1, roundi(total_length / target_spacing))
	var actual_spacing := total_length / float(segment_count)

	# 3. Sample uniformly by actual_spacing along the polyline (segment_count + 1 points total)
	result.append(pts[0])
	var seg_idx := 0
	var seg_start_dist := 0.0

	for k in range(1, segment_count):
		var target_dist := k * actual_spacing
		# Advance to the segment containing target_dist
		while seg_idx < seg_lengths.size() - 1 and seg_start_dist + seg_lengths[seg_idx] < target_dist:
			seg_start_dist += seg_lengths[seg_idx]
			seg_idx += 1

		var seg_len := seg_lengths[seg_idx]
		var t := (target_dist - seg_start_dist) / seg_len if seg_len > 0.0 else 0.0
		result.append(pts[seg_idx].lerp(pts[seg_idx + 1], t))

	# Use the original end point directly to avoid floating-point drift
	result.append(pts[pts.size() - 1])
	return result
	
func _point_in_rect(point: Vector2, rect: Rect2) -> bool:
	return rect.has_point(point)
