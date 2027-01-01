"""UC-parity specifications for Tesseract picture adjustment controls."""

PICTURE_CONTROL_SPECS = {
    "brightness": {
        "name": "Tone Mapping Brightness", "api_key": "bright_adj",
        "min": -5.0, "max": 5.0, "step": 1.0,
        "scale": 1.0, "offset": 0.0, "decimals": 1,
    },
    "punch": {
        "name": "Tone Mapping Punch", "api_key": "punch_adj",
        "min": -5.0, "max": 5.0, "step": 1.0,
        "scale": 1.0, "offset": 0.0, "decimals": 1,
    },
    "highlights": {
        "name": "Tone Mapping Highlights", "api_key": "hl_adj",
        "min": -5.0, "max": 5.0, "step": 1.0,
        "scale": -1.0, "offset": 0.0, "decimals": 1,
    },
    "highlight_colour": {
        "name": "Tone Mapping Highlight Colour", "api_key": "colour_adj",
        "min": -5.0, "max": 5.0, "step": 1.0,
        "scale": 1.0, "offset": 0.0, "decimals": 1,
    },
    "shadows": {
        "name": "Tone Mapping Shadows", "api_key": "shadow_adj",
        "min": -5.0, "max": 5.0, "step": 1.0,
        "scale": 1.0, "offset": 0.0, "decimals": 1,
    },
    "depth": {
        "name": "Tone Mapping Depth", "api_key": "depth_adj",
        "min": 0.0, "max": 5.0, "step": 0.5,
        "scale": 1.0, "offset": 0.0, "decimals": 1,
    },
    "scene_brightness": {
        "name": "Tone Mapping Scene Brightness", "api_key": "scene_bright",
        "min": -1.0, "max": 1.0, "step": 0.05,
        "scale": 1.0, "offset": 0.0, "decimals": 2,
    },
    "midtone_scaling": {
        "name": "Tone Mapping Mid-tone Scaling", "api_key": "avg_lum",
        "min": 1.0, "max": 5.0, "step": 1.0,
        "scale": 4.0, "offset": -0.25, "decimals": 0,
    },
    "midtone_contrast": {
        "name": "Tone Mapping Mid-tone Contrast", "api_key": "pop",
        "min": -30.0, "max": 30.0, "step": 2.0,
        "scale": 100.0, "offset": 0.0, "decimals": 0,
    },
    "highlight_brightness": {
        "name": "Tone Mapping Highlight Brightness", "api_key": "hl_lift",
        "min": 0.0, "max": 40.0, "step": 1.0,
        "scale": 100.0, "offset": 0.0, "decimals": 0,
    },
    "highlight_dimming": {
        "name": "Tone Mapping Highlight Dimming", "api_key": "fall_hl_mod",
        "min": 0.0, "max": 100.0, "step": 1.0,
        "scale": 100.0, "offset": 0.0, "decimals": 0,
    },
    "white_hot": {
        "name": "Tone Mapping White-hot", "api_key": "white_hot",
        "min": 0.0, "max": 100.0, "step": 5.0,
        "scale": 100.0, "offset": 0.0, "decimals": 0,
    },
    "clip_guard": {
        "name": "Tone Mapping Clip Guard", "api_key": "clip_guard",
        "min": 0.0, "max": 200.0, "step": 1.0,
        "scale": 100.0, "offset": 0.0, "decimals": 0,
    },
    "shadow_depth": {
        "name": "Tone Mapping Shadow Depth", "api_key": "shadow_depth",
        "min": 0.0, "max": 50.0, "step": 1.0,
        "scale": 100.0, "offset": 0.0, "decimals": 0,
    },
    "shadow_detail": {
        "name": "Tone Mapping Shadow Detail", "api_key": "shadow_keep",
        "min": 0.0, "max": 50.0, "step": 0.1,
        "scale": 1.0, "offset": 0.0, "decimals": 1,
    },
    "deep_lift": {
        "name": "Tone Mapping Deep Lift", "api_key": "deep_lift",
        "min": -1.0, "max": 1.4, "step": 0.05,
        "scale": 1.0, "offset": 0.0, "decimals": 2,
    },
    "black_floor_limit": {
        "name": "Tone Mapping Auto Black Floor Limit", "api_key": "black_auto_nits",
        "min": 0.02, "max": 0.3, "step": 0.01,
        "scale": 1.0, "offset": 0.0, "decimals": 2,
    },
    "black_floor_speed": {
        "name": "Tone Mapping Auto Black Floor Speed", "api_key": "black_auto_s",
        "min": 0.25, "max": 8.0, "step": 0.25,
        "scale": 1.0, "offset": 0.0, "decimals": 2,
    },
}
