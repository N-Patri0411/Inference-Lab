#include "ggml.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>

// Only capture the known synthetic fixture's boundary, when explicitly enabled.
// Limit the file to two 48-vector runs, including the 17-position prompt.
static void capture_activation(const ggml_tensor * tensor, const void * data, size_t size) {
    const char * path = std::getenv("LAB_ACTIVATION_FILE");
    if (!path || !std::strstr(tensor->name, "l_out-35")) return;
    if (tensor->type != GGML_TYPE_F32 || tensor->ne[0] != 5120 ||
        (size != 20480 && size != 17 * 20480)) std::abort();
    static size_t written = 0;
    if (written + size > 96 * 20480) std::abort();
    FILE * file = std::fopen(path, "ab");
    if (!file || std::fwrite(data, 1, size, file) != size || std::fclose(file)) std::abort();
    written += size;
    std::fprintf(stderr, "LAB_ACTIVATION %zu\n", size);
}
