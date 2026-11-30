function r(e){return e&&typeof e=="object"&&!Object.isFrozen(e)&&(Object.values(e).forEach(r),Object.freeze(e)),e}export{r as f};
