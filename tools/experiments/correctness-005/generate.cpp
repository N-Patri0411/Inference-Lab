// A single fixed, non-sensitive prompt. Record logits before greedy sampling.
#include "llama.h"
#include "ggml-rpc.h"
#include <cstdio>
#include <cstring>
#include <fstream>
#include <stdexcept>
#include <string>
#include <vector>

static bool capture(ggml_tensor * tensor, bool ask, void * user) {
    if (ask) return std::strcmp(tensor->name, "l_out-35") == 0;
    if (tensor->type != GGML_TYPE_F32 || !ggml_is_contiguous(tensor)) std::abort();
    std::vector<float> data(ggml_nelements(tensor));
    ggml_backend_tensor_get(tensor, data.data(), 0, ggml_nbytes(tensor));
    auto & stream = *static_cast<std::ofstream *>(user);
    stream.write(reinterpret_cast<const char *>(data.data()), ggml_nbytes(tensor));
    return bool(stream);
}

int main(int argc, char ** argv) {
    if (argc != 3) return 2;
    const bool remote = std::strcmp(argv[2], "remote") == 0;
    if (!remote && std::strcmp(argv[2], "local") != 0) return 2;
    llama_backend_init();
    auto gpu = ggml_backend_dev_by_name("CUDA0");
    if (!gpu) throw std::runtime_error("Missing CUDA0");
    ggml_backend_dev_t devices[] = {gpu, nullptr, nullptr};
    if (remote) {
        auto reg = ggml_backend_rpc_add_server("169.254.77.253:50052");
        if (!reg || ggml_backend_reg_dev_count(reg) != 1) throw std::runtime_error("Expected one worker GPU");
        ggml_backend_register(reg);
        devices[1] = ggml_backend_reg_dev_get(reg, 0);
    }
    std::vector<float> split(llama_max_devices(), 0);
    split[0] = 71;
    split[1] = 27;
    llama_model_tensor_buft_override overrides[] = {
        {"^output(_norm)?[.]weight$", ggml_backend_dev_buffer_type(gpu)}, {nullptr, nullptr}
    };
    auto mp = llama_model_default_params();
    mp.devices = devices;
    mp.n_gpu_layers = 99;
    mp.split_mode = LLAMA_SPLIT_MODE_LAYER;
    mp.tensor_split = remote ? split.data() : nullptr;
    mp.tensor_buft_overrides = overrides;
    auto model = llama_model_load_from_file(argv[1], mp);
    if (!model) throw std::runtime_error("Model load failed");
    auto vocab = llama_model_get_vocab(model);
    const int nv = llama_vocab_n_tokens(vocab);
    if (nv != 152064) throw std::runtime_error("Unexpected vocabulary size");
    const std::string prompt = "Explain how a computer sends a message over Ethernet in three simple sentences.\nAnswer:";
    std::vector<llama_token> tokens(128);
    int count = llama_tokenize(vocab, prompt.data(), prompt.size(), tokens.data(), tokens.size(), true, false);
    if (count <= 0) throw std::runtime_error("Tokenization failed");
    tokens.resize(count);
    std::ofstream prompt_ids("prompt.ids"), output("tokens.ids"), text("answer.txt");
    std::ofstream scores("logits.f32", std::ios::binary);
    std::ofstream activation;
    auto cp = llama_context_default_params();
    cp.n_ctx = 256;
    cp.n_batch = cp.n_ubatch = 128;
    cp.n_threads = cp.n_threads_batch = 6;
    if (!remote) {
        activation.open("activation.f32", std::ios::binary);
        cp.cb_eval = capture;
        cp.cb_eval_user_data = &activation;
    }
    auto ctx = llama_init_from_model(model, cp);
    if (!ctx) throw std::runtime_error("Context allocation failed");
    auto batch = llama_batch_ext_init(ctx);
    auto sampler = llama_sampler_init_greedy();
    for (auto id : tokens) prompt_ids << id << '\n';
    int pos = 0;
    for (int step = 0; step < 32; ++step) {
        llama_batch_ext_clear(batch);
        for (auto id : tokens) {
            int idx = llama_batch_ext_add_token(batch, 0, id);
            llama_pos position = pos++;
            llama_batch_ext_set_pos(batch, idx, &position);
        }
        llama_batch_ext_set_output_logits(batch, int(tokens.size())-1, true);
        if (llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch)) throw std::runtime_error("Inference failed");
        llama_synchronize(ctx);
        auto logits = llama_get_logits_ith(ctx, -1);
        if (!logits) throw std::runtime_error("Missing logits");
        scores.write(reinterpret_cast<const char *>(logits), nv * sizeof(float));
        auto id = llama_sampler_sample(sampler, ctx, -1);
        output << id << '\n';
        if (llama_vocab_is_eog(vocab, id)) break;
        char piece[512];
        int bytes = llama_token_to_piece(vocab, id, piece, sizeof(piece), 0, false);
        if (bytes < 0) throw std::runtime_error("Token conversion failed");
        text.write(piece, bytes);
        tokens.assign(1, id);
    }
    llama_sampler_free(sampler);
    llama_batch_ext_free(batch);
    llama_free(ctx);
    llama_model_free(model);
    llama_backend_free();
    return scores && output && text && prompt_ids && (remote || activation) ? 0 : 1;
}
