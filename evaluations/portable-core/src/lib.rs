//! Evaluation only. Uses the actual portable crates, not a second algorithm.
use rebsync_core::{blob::{self, BlobRecipe}, cas::Cas, storage::MemoryObjectStorage};

pub fn observe(domain: &str, chunk_bytes: u64, data: &[u8]) -> Result<BlobRecipe, String> {
    let store = MemoryObjectStorage::new();
    let cas = Cas::new(&store, domain).map_err(|e| e.to_string())?;
    // Host budget for this probe, not a protocol invariant.
    if data.len() > 16 * 1024 * 1024 || chunk_bytes > 16 * 1024 * 1024 {
        return Err("evaluation memory budget exceeded".into());
    }
    let recipe = blob::ingest(&cas, data, chunk_bytes).map_err(|e| e.to_string())?;
    blob::verify(&cas, &recipe).map_err(|e| e.to_string())?;
    Ok(recipe)
}

pub fn catalogue_alias(selector: &str) -> bool {
    ragbaz_unit_core::VersionSelector::is_alias(selector)
}

#[cfg(feature = "component")]
mod component {
    use super::*;
    use rebsync_core::cas::ChunkRef;
    wit_bindgen::generate!({ path: "wit", world: "probe", generate_all });
    use exports::ragbaz::artifact_probe::preservation::{Guest, Observation};
    use ragbaz::substrate::values::{FixedRecipe, BackendCapabilities, ChunkRef as WitChunk};
    struct Component;
    fn to_native(r: FixedRecipe) -> Result<BlobRecipe, String> {
        let chunks = r.chunks.into_iter().map(|c| ChunkRef::new(&c.domain, &c.sha256, c.size).map_err(|e| e.to_string())).collect::<Result<Vec<_>, _>>()?;
        Ok(BlobRecipe { schema: "rbq.blob-recipe.v1".into(), domain: r.domain, sha256: r.sha256, size: r.size, chunk_bytes: r.chunk_bytes, chunks })
    }
    fn to_wit(r: BlobRecipe) -> FixedRecipe {
        FixedRecipe { domain: r.domain, sha256: r.sha256, size: r.size, chunk_bytes: r.chunk_bytes, chunks: r.chunks.iter().map(|c| WitChunk {domain:c.domain().into(),sha256:c.sha256().into(),size:c.size()}).collect() }
    }
    impl Guest for Component {
        fn echo_capabilities(value: BackendCapabilities) -> BackendCapabilities { value }
        fn recipe_identity(recipe: FixedRecipe) -> Result<String, String> {
            to_native(recipe)?.recipe_id().map_err(|_| "invalid recipe".into())
        }
        fn observe_blob(domain: String, chunk_bytes: u64, data: Vec<u8>) -> Result<Observation, String> {
            let recipe = observe(&domain, chunk_bytes, &data)?;
            let recipe_id = recipe.recipe_id().map_err(|e| e.to_string())?;
            Ok(Observation { recipe: to_wit(recipe), recipe_id })
        }
        fn catalogue_alias(selector: String) -> bool {
            catalogue_alias(&selector)
        }
    }
    export!(Component);
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn actual_core_and_catalogue() {
        let recipe = observe("0123456789abcdef0123456789abcdef", 5, b"hello").unwrap();
        assert_eq!(recipe.recipe_id().unwrap(), "a8e1ed896881f0ec8155249f1e0f397a0fd93a8f862cb9391a38ac84f95bf82f");
        assert!(catalogue_alias("latest-1"));
        assert!(!catalogue_alias("1.0.0"));
        let empty = observe(&recipe.domain, 5, b"").unwrap();
        assert_eq!(empty.size, 0);
        assert!(empty.chunks.is_empty());
    }
}
