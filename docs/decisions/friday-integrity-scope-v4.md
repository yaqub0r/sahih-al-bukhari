# Immutable closure reuse within one operation

The v4 integrity helper retains every v3 seal, ownership/method/code check,
forbidden-path check, failure poisoning, output-registration ban and validator
restoration. It additionally pins its own implementation. No semantic judgment
or top-level host derivation is cached, and no cache survives the operation.

The cache key identifies the actual policy, validator code and normalized root
set. Every registered raw dependency and authority prefix is fully rechecked
before a hit and after a miss. Their bytes cannot change during the operation;
a new unrelated immutable input cannot alter an already validated closed graph.
It therefore need not invalidate that graph's cached result. Any drift fails
closed and poisons the entire operation.

Independent synthetic tests demonstrated that three unrelated additions caused
four v3 walks of an unchanged closure, versus one with v4 and identical results.
This is a validation-work measurement, not a model-token or subscription saving.
Actual stages retain their own host captures, semantic qualification and limits.
New private drivers select v4 consistently; frozen v3 evidence stays unchanged.
