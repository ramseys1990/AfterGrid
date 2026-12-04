"""Build a Git reference-advertisement fixture; no network requests."""
def packet(line):
    return f"{len(line)+4:04x}".encode("ascii")+line

def advertisement(sha, name="refs/heads/main", extra=()):
    return (packet(b"# service=git-upload-pack\n")+b"0000"+
            packet((sha+" "+name).encode("ascii")+b"\0multi_ack object-format=sha1\n")+
            b"".join(packet(line) for line in extra)+b"0000")
