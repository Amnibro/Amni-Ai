"""Small byte-level BPE tokenizer trained on the bootstrap corpus (Hugging Face tokenizers backend)."""
from pathlib import Path
from tokenizers import Tokenizer, models, trainers, pre_tokenizers, decoders

SPECIAL = ["<pad>", "<bos>", "<eos>"]


class BPE:
    def __init__(self, vocab_size=4096):
        self.vocab_size = vocab_size
        self.tk = None

    def train(self, text, max_chars=20_000_000):
        tk = Tokenizer(models.BPE())
        tk.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
        tk.decoder = decoders.ByteLevel()
        tr = trainers.BpeTrainer(vocab_size=self.vocab_size, special_tokens=SPECIAL,
                                 initial_alphabet=pre_tokenizers.ByteLevel.alphabet(), show_progress=False)
        chunk = text[:max_chars]
        tk.train_from_iterator((chunk[i:i + 100_000] for i in range(0, len(chunk), 100_000)), tr)
        self.tk = tk

    def encode(self, text):
        return self.tk.encode(text).ids

    def decode(self, ids):
        return self.tk.decode([int(i) for i in ids], skip_special_tokens=True)

    @property
    def size(self):
        return self.tk.get_vocab_size()

    @property
    def eos(self):
        return self.tk.token_to_id("<eos>")

    def save(self, path):
        self.tk.save(str(path))

    @classmethod
    def load(cls, path):
        t = cls()
        t.tk = Tokenizer.from_file(str(path))
        t.vocab_size = t.tk.get_vocab_size()
        return t
