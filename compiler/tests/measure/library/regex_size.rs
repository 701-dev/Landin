// The Rust counterpart of script_size.ldn: one ASCII pattern compiled and
// matched once, built with the regex crate's default features and with
// `default-features = false` and `std` alone, which leaves out its
// Unicode tables and its literal optimizations.
fn main() {
    let pattern = regex::Regex::new("[a-z]+").unwrap_or_else(|_| std::process::exit(1));
    std::process::exit(if pattern.is_match(std::hint::black_box("landin")) { 0 } else { 1 });
}
