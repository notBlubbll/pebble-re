use std::{env, fs, io::Write, process};

fn main() {
    let mut args = env::args().skip(1);
    let arg = args.next().unwrap_or_else(|| {
        eprintln!("usage: pebble-naga-probe (--control | <wgsl-file>) [--spirv <new-file>]");
        process::exit(2)
    });
    let output = match args.next() {
        None => None,
        Some(flag) if flag == "--spirv" => Some(args.next().unwrap_or_else(|| {
            eprintln!("--spirv needs a new output path");
            process::exit(2)
        })),
        Some(_) => {
            eprintln!("unknown argument");
            process::exit(2)
        }
    };
    if args.next().is_some() {
        eprintln!("unexpected extra argument");
        process::exit(2)
    }
    let source = if arg == "--control" {
        "@compute @workgroup_size(1) fn main() {}".to_string()
    } else {
        fs::read_to_string(&arg).unwrap_or_else(|error| {
            eprintln!("read failed: {error}");
            process::exit(2)
        })
    };
    let module = naga::front::wgsl::parse_str(&source).unwrap_or_else(|error| {
        eprintln!("WGSL parse failed: {error}");
        process::exit(1)
    });
    let info = naga::valid::Validator::new(
        naga::valid::ValidationFlags::all(),
        naga::valid::Capabilities::all(),
    )
    .validate(&module)
    .unwrap_or_else(|error| {
        eprintln!("validation failed: {error}");
        process::exit(1)
    });
    let words = naga::back::spv::write_vec(&module, &info, &Default::default(), None)
        .unwrap_or_else(|error| {
            eprintln!("SPIR-V generation failed: {error}");
            process::exit(1)
        });
    println!("parsed and validated: {} entry points, {} SPIR-V words",
             module.entry_points.len(), words.len());
    for entry in &module.entry_points {
        println!("entry: {:?} {}", entry.stage, entry.name);
    }
    if let Some(path) = output {
        let mut file = fs::OpenOptions::new().write(true).create_new(true)
            .open(&path).unwrap_or_else(|error| {
                eprintln!("refusing to overwrite or unable to create output: {error}");
                process::exit(2)
            });
        for word in words {
            file.write_all(&word.to_le_bytes()).unwrap_or_else(|error| {
                eprintln!("SPIR-V write failed: {error}");
                process::exit(2)
            });
        }
        println!("SPIR-V written to {path}");
    }
}
