use fraud_scorer::score_from_json;
use std::io::{self, Read, Write};

fn main() {
    let mut input = String::new();
    if let Err(e) = io::stdin().read_to_string(&mut input) {
        eprintln!("failed to read stdin: {e}");
        std::process::exit(1);
    }

    match score_from_json(input.trim()) {
        Ok(result) => {
            match serde_json::to_string(&result) {
                Ok(json) => {
                    let mut stdout = io::stdout();
                    if let Err(e) = writeln!(stdout, "{json}") {
                        eprintln!("failed to write stdout: {e}");
                        std::process::exit(1);
                    }
                }
                Err(e) => {
                    eprintln!("failed to serialize result: {e}");
                    std::process::exit(1);
                }
            }
        }
        Err(e) => {
            eprintln!("invalid input: {e}");
            std::process::exit(1);
        }
    }
}
