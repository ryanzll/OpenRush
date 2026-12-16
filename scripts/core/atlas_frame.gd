class_name AtlasFrame
extends RefCounted

## A single frame from an atlas. texture already uses AtlasTexture.margin to restore
## the trimmed transparent borders, so its size and position match the original canvas
## and it can be handed directly to UI controls.

var texture: AtlasTexture
var size: Vector2            # original canvas: source_w x source_h
var foot_offset: Vector2     # Assign to Sprite2D.offset: puts the bottom-center of the canvas on the node origin (feet).
