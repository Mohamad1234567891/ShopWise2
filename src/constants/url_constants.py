"""
Shared URL knowledge: the second-level domain list (co, com, net, or...) used to
    recognize two-part country domains such as example.com.tr, so domain extraction
    always keeps the real store domain.
"""

SECOND_LEVEL = {
    "co",
    "com",
    "net",
    "org",
    "gov",
    "edu",
    "ac",
    "or",
    "ne",
    "go",
    "gob",
    "ltd",
    "plc",
}
