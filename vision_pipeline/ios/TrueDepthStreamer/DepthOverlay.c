// Adapted from Apple's TrueDepth sample. See ../LICENSE.txt.
#include "DepthOverlay.h"
#include <dispatch/dispatch.h>
#include <math.h>
#include <stdint.h>
#include <stdlib.h>

enum { colorCount = 512, binsPerMeter = 8000, binCount = 5 * binsPerMeter };
typedef struct { uint8_t red, green, blue, alpha; } Pixel;
static Pixel palette[colorCount];

static double wave(double position, double phase) {
    double value = (sin(2 * M_PI * (position - 0.25 + phase)) + 1) / 2;
    double flattened = sin(M_PI / 2 * value);
    return flattened * flattened;
}

static double attenuation(double position) {
    return 1 - pow((cos(position * 8 * M_PI) + 1) / 2, 0.125);
}

static void makePalette(void *unused) {
    palette[0] = (Pixel){0, 0, 0, 255};
    for (int i = 1; i < colorCount; ++i) {
        double position = (double)i / (colorCount - 1);
        double red = wave(position, -0.25), blue = wave(position, 0.25);
        if (position < 0.125) red *= attenuation(position);
        if (position > 0.875) blue *= attenuation(1 - position);
        palette[i] = (Pixel){255 * red, 255 * wave(position, 0), 255 * blue, 255};
    }
}

// Reserve the extra bin for invalid or out-of-range samples.
static inline int depthBin(float meters) {
    return meters > 0 && meters < 5 ? (int)(meters * binsPerMeter) : binCount;
}

CGImageRef CreateDepthOverlay(const float *meters, size_t width, size_t height) {
    static dispatch_once_t initialized;
    dispatch_once_f(&initialized, NULL, makePalette);

    size_t count = width * height;
    uint32_t *bins = calloc(binCount + 1, sizeof(*bins));
    if (!bins) return NULL;
    for (size_t i = 0; i < count; ++i) ++bins[depthBin(meters[i])];

    size_t valid = count - bins[binCount];
    size_t cumulative = 0;
    for (int i = 0; i < binCount; ++i) {
        cumulative += bins[i];
        // The original JET shader indexes its palette by inverse cumulative frequency.
        bins[i] = valid ? (uint32_t)(colorCount * (valid - cumulative) / valid) : 0;
        if (bins[i] == colorCount) bins[i] = colorCount - 1;
    }
    bins[binCount] = 0;

    CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    CGContextRef bitmap = CGBitmapContextCreate(NULL, width, height, 8, 0, space,
                                                kCGImageAlphaPremultipliedLast | kCGBitmapByteOrder32Big);
    CGColorSpaceRelease(space);
    CGImageRef image = NULL;
    if (bitmap) {
        uint8_t *base = CGBitmapContextGetData(bitmap);
        size_t stride = CGBitmapContextGetBytesPerRow(bitmap);
        for (size_t y = 0; y < height; ++y) {
            Pixel *row = (Pixel *)(base + y * stride);
            for (size_t x = 0; x < width; ++x) {
                row[x] = palette[bins[depthBin(meters[y * width + x])]];
            }
        }
        image = CGBitmapContextCreateImage(bitmap);
        CGContextRelease(bitmap);
    }
    free(bins);
    return image;
}
