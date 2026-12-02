#pragma once

#include <CoreGraphics/CoreGraphics.h>

CGImageRef _Nullable CreateDepthOverlay(const float * _Nonnull meters,
                                        size_t width, size_t height) CF_RETURNS_RETAINED;
