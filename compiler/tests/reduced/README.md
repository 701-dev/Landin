# Native reduced conversion comparison

Run in the development shell on Linux x86-64 with F16C, after building
the compiler. GCC uses F16C for `_Float16` and its runtime for `__bf16`
on this baseline. Both take exact binary32 inputs. The comparison
normalizes native NaN payloads, since the storage API promises canonical
bits even on targets whose arithmetic preserves payloads.

```sh
d=$(mktemp -d)
gcc -O2 -mf16c -c compiler/tests/reduced/oracle.c -o "$d/oracle.o"
ar rcs "$d/libreduced_oracle.a" "$d/oracle.o"
compiler/ada/build/nix-x86_64-linux/debug/bin/refine compile --link=libc \
    -L "$d" compiler/tests/reduced/compare.ldn -o "$d/compare"
"$d/compare"
```

Zero means agreement. Status 1 through 10 names the first differing
binary16 input, 11 through 20 the corresponding bfloat16 input.
The runtime fixture `reduced-precision` separately covers direct binary64
rounding, including values that a binary32 intermediate would change.
