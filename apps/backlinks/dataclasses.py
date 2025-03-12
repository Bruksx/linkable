from dataclasses import dataclass
from typing import List, Optional

@dataclass
class Sentence:
    highlight_link: str
    complete_sentence: str

@dataclass
class Result:
    url: str
    sentences: List[Sentence]

@dataclass
class Data:
    topic: Optional[str]
    result: Optional[List[Result]]
    domain_list: Optional[List[str]]
    landing_page: Optional[str]
    domain_not_found: Optional[List[str]]
    generated_phrases: Optional[List[str]]