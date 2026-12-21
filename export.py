    try:
        paths = collect_files(root, args.paths, output, extensions)
        if not paths:
            parser.error("No matching source files found.")
        sources = [
            (path.relative_to(root).as_posix(), path.read_text(encoding="utf-8-sig"))
            for path in paths
        ]
        parts = build_parts(sources, args.max_chars)
        output.mkdir(parents=True, exist_ok=False)
        # Write bytes to prevent Windows from expanding LF into CRLF.
        width = max(3, len(str(len(parts))))
        for i, part in enumerate(parts, 1):
            target = output / f"part_{i:0{width}d}_of_{len(parts):0{width}d}.txt"
            target.write_bytes(part.encode("utf-8"))
            print(f"{target.name}: {len(part):,} characters")
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(1, f"Export failed: {error}\n")

    print(f"\nExported {len(sources)} files in {len(parts)} submissions: {output}")
    print("Inspect the files for sensitive information before submitting them.")


if __name__ == "__main__":
    main()
