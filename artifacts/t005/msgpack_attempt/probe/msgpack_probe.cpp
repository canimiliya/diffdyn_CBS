#include <msgpack.hpp>

#include <iostream>
#include <vector>

int main() {
    const std::vector<int> input{1, 2, 3};

    msgpack::sbuffer buffer;
    msgpack::pack(buffer, input);

    msgpack::object_handle handle =
        msgpack::unpack(buffer.data(), buffer.size());

    std::vector<int> output;
    handle.get().convert(output);

    if (output != input) {
        std::cerr << "MessagePack round-trip mismatch\n";
        return 1;
    }

    std::cout << "MessagePack C++ probe passed\n";
    return 0;
}
